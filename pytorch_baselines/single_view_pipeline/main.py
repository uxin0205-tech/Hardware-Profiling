import argparse
import json
import math
import warnings
from abc import ABCMeta, abstractmethod
from collections import abc as collections_abc
from functools import partial
from itertools import repeat
from pathlib import Path
from typing import Union
import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
import torch.utils.checkpoint as checkpoint
from torch import Tensor
from torch.nn.functional import scaled_dot_product_attention
from torchvision.transforms import functional as TF
from ultralytics import YOLO

coco_wholebody = [[15, 13], [13, 11], [16, 14], [14, 12], [11, 12], [5, 11], [6, 12], [5, 6], [5, 7], [6, 8], [7, 9], [8, 10], [1, 2], [0, 1], [0, 2], [1, 3], [2, 4], [3, 5], [4, 6], [15, 19], [15, 18], [15, 17], [16, 22], [16, 20], [16, 21], [24, 4], [38, 3], [53, 0], [59, 2], [2, 62], [65, 1], [1, 68], [23, 24], [24, 25], [25, 26], [26, 27], [27, 28], [28, 29], [29, 30], [30, 31], [31, 32], [32, 33], [33, 34], [34, 35], [35, 36], [36, 37], [37, 38], [38, 39], [23, 40], [40, 41], [41, 42], [42, 43], [43, 44], [44, 50], [39, 49], [49, 48], [48, 47], [47, 46], [46, 45], [45, 50], [23, 59], [59, 60], [60, 61], [61, 62], [62, 50], [62, 63], [63, 64], [64, 59], [39, 68], [68, 67], [67, 66], [66, 65], [65, 50], [65, 70], [70, 69], [69, 68], [50, 51], [51, 52], [52, 53], [53, 54], [54, 55], [55, 56], [56, 57], [57, 58], [58, 53], [56, 74], [77, 35], [71, 27], [71, 82], [71, 72], [72, 73], [73, 74], [74, 75], [75, 76], [76, 77], [77, 78], [78, 79], [79, 80], [80, 81], [81, 82], [71, 83], [83, 84], [84, 85], [85, 86], [86, 87], [87, 77], [71, 90], [90, 89], [89, 88], [88, 77], [91, 9], [91, 92], [91, 96], [91, 100], [91, 104], [91, 108], [92, 93], [93, 94], [94, 95], [96, 97], [97, 98], [98, 99], [100, 101], [101, 102], [102, 103], [104, 105], [105, 106], [106, 107], [108, 109], [109, 110], [110, 111], [93, 96], [96, 100], [100, 104], [104, 108], [112, 10], [112, 113], [112, 117], [112, 121], [112, 125], [112, 129], [113, 114], [114, 115], [115, 116], [117, 118], [118, 119], [119, 120], [121, 122], [122, 123], [123, 124], [125, 126], [126, 127], [127, 128], [129, 130], [130, 131], [131, 132], [114, 117], [117, 121], [121, 125], [125, 129]]

def _get_max_preds(heatmaps):
    assert isinstance(heatmaps, np.ndarray), 'heatmaps should be numpy.ndarray'
    assert heatmaps.ndim == 4, 'batch_images should be 4-ndim'
    N, K, _, W = heatmaps.shape
    heatmaps_reshaped = heatmaps.reshape((N, K, -1))
    idx = np.argmax(heatmaps_reshaped, 2).reshape((N, K, 1))
    maxvals = np.amax(heatmaps_reshaped, 2).reshape((N, K, 1))
    preds = np.tile(idx, (1, 1, 2)).astype(np.float32)
    preds[:, :, 0] = preds[:, :, 0] % W
    preds[:, :, 1] = preds[:, :, 1] // W
    preds = np.where(np.tile(maxvals, (1, 1, 2)) > 0.0, preds, -1)
    return (preds, maxvals)

def _gaussian_blur(heatmaps, kernel=11):
    assert kernel % 2 == 1
    border = (kernel - 1) // 2
    batch_size = heatmaps.shape[0]
    num_joints = heatmaps.shape[1]
    height = heatmaps.shape[2]
    width = heatmaps.shape[3]
    for i in range(batch_size):
        for j in range(num_joints):
            origin_max = np.max(heatmaps[i, j])
            dr = np.zeros((height + 2 * border, width + 2 * border), dtype=np.float32)
            dr[border:-border, border:-border] = heatmaps[i, j].copy()
            dr = cv2.GaussianBlur(dr, (kernel, kernel), 0)
            heatmaps[i, j] = dr[border:-border, border:-border].copy()
            heatmaps[i, j] *= origin_max / np.max(heatmaps[i, j])
    return heatmaps

def post_dark_udp(coords, batch_heatmaps, kernel=3):
    if not isinstance(batch_heatmaps, np.ndarray):
        batch_heatmaps = batch_heatmaps.cpu().numpy()
    B, K, H, W = batch_heatmaps.shape
    N = coords.shape[0]
    assert B == 1 or B == N
    for heatmaps in batch_heatmaps:
        for heatmap in heatmaps:
            cv2.GaussianBlur(heatmap, (kernel, kernel), 0, heatmap)
    np.clip(batch_heatmaps, 0.001, 50, batch_heatmaps)
    np.log(batch_heatmaps, batch_heatmaps)
    batch_heatmaps_pad = np.pad(batch_heatmaps, ((0, 0), (0, 0), (1, 1), (1, 1)), mode='edge').flatten()
    index = coords[..., 0] + 1 + (coords[..., 1] + 1) * (W + 2)
    index += (W + 2) * (H + 2) * np.arange(0, B * K).reshape(-1, K)
    index = index.astype(int).reshape(-1, 1)
    i_ = batch_heatmaps_pad[index]
    ix1 = batch_heatmaps_pad[index + 1]
    iy1 = batch_heatmaps_pad[index + W + 2]
    ix1y1 = batch_heatmaps_pad[index + W + 3]
    ix1_y1_ = batch_heatmaps_pad[index - W - 3]
    ix1_ = batch_heatmaps_pad[index - 1]
    iy1_ = batch_heatmaps_pad[index - 2 - W]
    dx = 0.5 * (ix1 - ix1_)
    dy = 0.5 * (iy1 - iy1_)
    derivative = np.concatenate([dx, dy], axis=1)
    derivative = derivative.reshape(N, K, 2, 1)
    dxx = ix1 - 2 * i_ + ix1_
    dyy = iy1 - 2 * i_ + iy1_
    dxy = 0.5 * (ix1y1 - ix1 - iy1 + i_ + i_ - ix1_ - iy1_ + ix1_y1_)
    hessian = np.concatenate([dxx, dxy, dxy, dyy], axis=1)
    hessian = hessian.reshape(N, K, 2, 2)
    hessian = np.linalg.inv(hessian + np.finfo(np.float32).eps * np.eye(2))
    coords -= np.einsum('ijmn,ijnk->ijmk', hessian, derivative).squeeze()
    return coords

def transform_preds(coords, center, scale, output_size, use_udp=False):
    assert coords.shape[1] in (2, 4, 5)
    assert len(center) == 2
    assert len(scale) == 2
    assert len(output_size) == 2
    scale = scale * 200.0
    if use_udp:
        scale_x = scale[0] / (output_size[0] - 1.0)
        scale_y = scale[1] / (output_size[1] - 1.0)
    else:
        scale_x = scale[0] / output_size[0]
        scale_y = scale[1] / output_size[1]
    target_coords = np.ones_like(coords)
    target_coords[:, 0] = coords[:, 0] * scale_x + center[0] - scale[0] * 0.5
    target_coords[:, 1] = coords[:, 1] * scale_y + center[1] - scale[1] * 0.5
    return target_coords

def _taylor(heatmap, coord):
    H, W = heatmap.shape[:2]
    px, py = (int(coord[0]), int(coord[1]))
    if 1 < px < W - 2 and 1 < py < H - 2:
        dx = 0.5 * (heatmap[py][px + 1] - heatmap[py][px - 1])
        dy = 0.5 * (heatmap[py + 1][px] - heatmap[py - 1][px])
        dxx = 0.25 * (heatmap[py][px + 2] - 2 * heatmap[py][px] + heatmap[py][px - 2])
        dxy = 0.25 * (heatmap[py + 1][px + 1] - heatmap[py - 1][px + 1] - heatmap[py + 1][px - 1] + heatmap[py - 1][px - 1])
        dyy = 0.25 * (heatmap[py + 2 * 1][px] - 2 * heatmap[py][px] + heatmap[py - 2 * 1][px])
        derivative = np.array([[dx], [dy]])
        hessian = np.array([[dxx, dxy], [dxy, dyy]])
        if dxx * dyy - dxy ** 2 != 0:
            hessianinv = np.linalg.inv(hessian)
            offset = -hessianinv @ derivative
            offset = np.squeeze(np.array(offset.T), axis=0)
            coord += offset
    return coord

def keypoints_from_heatmaps(heatmaps, center, scale, unbiased=False, post_process='default', kernel=11, valid_radius_factor=0.0546875, use_udp=False, target_type='GaussianHeatmap'):
    heatmaps = heatmaps.copy()
    if unbiased:
        assert post_process not in [False, None, 'megvii']
    if post_process in ['megvii', 'unbiased']:
        assert kernel > 0
    if use_udp:
        assert not post_process == 'megvii'
    if post_process is False:
        warnings.warn('post_process=False is deprecated, please use post_process=None instead', DeprecationWarning)
        post_process = None
    elif post_process is True:
        if unbiased is True:
            warnings.warn("post_process=True, unbiased=True is deprecated, please use post_process='unbiased' instead", DeprecationWarning)
            post_process = 'unbiased'
        else:
            warnings.warn("post_process=True, unbiased=False is deprecated, please use post_process='default' instead", DeprecationWarning)
            post_process = 'default'
    elif post_process == 'default':
        if unbiased is True:
            warnings.warn("unbiased=True is deprecated, please use post_process='unbiased' instead", DeprecationWarning)
            post_process = 'unbiased'
    if post_process == 'megvii':
        heatmaps = _gaussian_blur(heatmaps, kernel=kernel)
    N, K, H, W = heatmaps.shape
    if use_udp:
        if target_type.lower() == 'GaussianHeatMap'.lower():
            preds, maxvals = _get_max_preds(heatmaps)
            preds = post_dark_udp(preds, heatmaps, kernel=kernel)
        elif target_type.lower() == 'CombinedTarget'.lower():
            for person_heatmaps in heatmaps:
                for i, heatmap in enumerate(person_heatmaps):
                    kt = 2 * kernel + 1 if i % 3 == 0 else kernel
                    cv2.GaussianBlur(heatmap, (kt, kt), 0, heatmap)
            valid_radius = valid_radius_factor * H
            offset_x = heatmaps[:, 1::3, :].flatten() * valid_radius
            offset_y = heatmaps[:, 2::3, :].flatten() * valid_radius
            heatmaps = heatmaps[:, ::3, :]
            preds, maxvals = _get_max_preds(heatmaps)
            index = preds[..., 0] + preds[..., 1] * W
            index += W * H * np.arange(0, N * K / 3)
            index = index.astype(int).reshape(N, K // 3, 1)
            preds += np.concatenate((offset_x[index], offset_y[index]), axis=2)
        else:
            raise ValueError("target_type should be either 'GaussianHeatmap' or 'CombinedTarget'")
    else:
        preds, maxvals = _get_max_preds(heatmaps)
        if post_process == 'unbiased':
            heatmaps = np.log(np.maximum(_gaussian_blur(heatmaps, kernel), 1e-10))
            for n in range(N):
                for k in range(K):
                    preds[n][k] = _taylor(heatmaps[n][k], preds[n][k])
        elif post_process is not None:
            for n in range(N):
                for k in range(K):
                    heatmap = heatmaps[n][k]
                    px = int(preds[n][k][0])
                    py = int(preds[n][k][1])
                    if 1 < px < W - 1 and 1 < py < H - 1:
                        diff = np.array([heatmap[py][px + 1] - heatmap[py][px - 1], heatmap[py + 1][px] - heatmap[py - 1][px]])
                        preds[n][k] += np.sign(diff) * 0.25
                        if post_process == 'megvii':
                            preds[n][k] += 0.5
    for i in range(N):
        preds[i] = transform_preds(preds[i], center[i], scale[i], [W, H], use_udp=use_udp)
    if post_process == 'megvii':
        maxvals = maxvals / 255.0 + 0.5
    return (preds, maxvals)

def get_warp_matrix(theta, size_input, size_dst, size_target):
    theta = np.deg2rad(theta)
    matrix = np.zeros((2, 3), dtype=np.float32)
    scale_x = size_dst[0] / size_target[0]
    scale_y = size_dst[1] / size_target[1]
    matrix[0, 0] = math.cos(theta) * scale_x
    matrix[0, 1] = -math.sin(theta) * scale_x
    matrix[0, 2] = scale_x * (-0.5 * size_input[0] * math.cos(theta) + 0.5 * size_input[1] * math.sin(theta) + 0.5 * size_target[0])
    matrix[1, 0] = math.sin(theta) * scale_y
    matrix[1, 1] = math.cos(theta) * scale_y
    matrix[1, 2] = scale_y * (-0.5 * size_input[0] * math.sin(theta) - 0.5 * size_input[1] * math.cos(theta) + 0.5 * size_target[1])
    return matrix

def rotate_point(pt, angle_rad):
    assert len(pt) == 2
    sn, cs = (np.sin(angle_rad), np.cos(angle_rad))
    new_x = pt[0] * cs - pt[1] * sn
    new_y = pt[0] * sn + pt[1] * cs
    rotated_pt = [new_x, new_y]
    return rotated_pt

def _get_3rd_point(a, b):
    assert len(a) == 2
    assert len(b) == 2
    direction = a - b
    third_pt = b + np.array([-direction[1], direction[0]], dtype=np.float32)
    return third_pt

def get_affine_transform(center, scale, rot, output_size, shift=(0.0, 0.0), inv=False):
    assert len(center) == 2
    assert len(scale) == 2
    assert len(output_size) == 2
    assert len(shift) == 2
    scale_tmp = scale * 200.0
    shift = np.array(shift)
    src_w = scale_tmp[0]
    dst_w = output_size[0]
    dst_h = output_size[1]
    rot_rad = np.pi * rot / 180
    src_dir = rotate_point([0.0, src_w * -0.5], rot_rad)
    dst_dir = np.array([0.0, dst_w * -0.5])
    src = np.zeros((3, 2), dtype=np.float32)
    src[0, :] = center + scale_tmp * shift
    src[1, :] = center + src_dir + scale_tmp * shift
    src[2, :] = _get_3rd_point(src[0, :], src[1, :])
    dst = np.zeros((3, 2), dtype=np.float32)
    dst[0, :] = [dst_w * 0.5, dst_h * 0.5]
    dst[1, :] = np.array([dst_w * 0.5, dst_h * 0.5]) + dst_dir
    dst[2, :] = _get_3rd_point(dst[0, :], dst[1, :])
    if inv:
        trans = cv2.getAffineTransform(np.float32(dst), np.float32(src))
    else:
        trans = cv2.getAffineTransform(np.float32(src), np.float32(dst))
    return trans

class TopDownAffine:

    def __init__(self, use_udp=False):
        self.use_udp = use_udp

    def __call__(self, results):
        image_size = results['image_size']
        img = results['img']
        c = results['center']
        s = results['scale']
        r = results['rotation']
        if self.use_udp:
            trans = get_warp_matrix(r, c * 2.0, image_size - 1.0, s * 200.0)
            if not isinstance(img, list):
                img = cv2.warpAffine(img, trans, (int(image_size[0]), int(image_size[1])), flags=cv2.INTER_LINEAR)
            else:
                img = [cv2.warpAffine(i, trans, (int(image_size[0]), int(image_size[1])), flags=cv2.INTER_LINEAR) for i in img]
        else:
            trans = get_affine_transform(c, s, r, image_size)
            if not isinstance(img, list):
                img = cv2.warpAffine(img, trans, (int(image_size[0]), int(image_size[1])), flags=cv2.INTER_LINEAR)
            else:
                img = [cv2.warpAffine(i, trans, (int(image_size[0]), int(image_size[1])), flags=cv2.INTER_LINEAR) for i in img]
        results['img'] = img
        return results

def _box2cs(model_input_size, box):
    x, y, w, h = box[:4]
    aspect_ratio = model_input_size[0] / model_input_size[1]
    center = np.array([x + w * 0.5, y + h * 0.5], dtype=np.float32)
    if w > aspect_ratio * h:
        h = w * 1.0 / aspect_ratio
    elif w < aspect_ratio * h:
        w = h * aspect_ratio
    scale = np.array([w / 200.0, h / 200.0], dtype=np.float32)
    scale = scale * 1.0
    return (center, scale)

class ComposeTransforms:

    def __init__(self, transforms):
        self.transforms = transforms

    def __call__(self, results):
        for transform in self.transforms:
            results = transform(results)
        return results

class BaseTransform:

    def transform(self, img):
        raise NotImplementedError

    def __call__(self, results):
        img = results['img']
        if isinstance(img, (list, tuple)):
            results['img'] = [self.transform(im) for im in img]
        else:
            results['img'] = self.transform(img)
        return results

class BGR2RGB(BaseTransform):

    def transform(self, img):
        return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

class ToTensor(BaseTransform):

    def transform(self, img):
        return TF.to_tensor(img)

class NormalizeTensor(BaseTransform):

    def __init__(self, mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]):
        self.mean = mean
        self.std = std

    def transform(self, img):
        return TF.normalize(img, mean=self.mean, std=self.std)

def drop_path(x, drop_prob: float=0.0, training: bool=False, scale_by_keep: bool=True):
    if drop_prob == 0.0 or not training:
        return x
    keep_prob = 1 - drop_prob
    shape = (x.shape[0],) + (1,) * (x.ndim - 1)
    random_tensor = x.new_empty(shape).bernoulli_(keep_prob)
    if keep_prob > 0.0 and scale_by_keep:
        random_tensor.div_(keep_prob)
    return x * random_tensor

def _ntuple(n):

    def parse(x):
        if isinstance(x, collections_abc.Iterable) and (not isinstance(x, str)):
            return x
        return tuple(repeat(x, n))
    return parse
to_1tuple = _ntuple(1)
to_2tuple = _ntuple(2)
to_3tuple = _ntuple(3)
to_4tuple = _ntuple(4)
to_ntuple = _ntuple

def _trunc_normal_(tensor, mean, std, a, b):

    def norm_cdf(x):
        return (1.0 + math.erf(x / math.sqrt(2.0))) / 2.0
    if mean < a - 2 * std or mean > b + 2 * std:
        warnings.warn('mean is more than 2 std from [a, b] in nn.init.trunc_normal_. The distribution of values may be incorrect.', stacklevel=2)
    l = norm_cdf((a - mean) / std)
    u = norm_cdf((b - mean) / std)
    tensor.uniform_(2 * l - 1, 2 * u - 1)
    tensor.erfinv_()
    tensor.mul_(std * math.sqrt(2.0))
    tensor.add_(mean)
    tensor.clamp_(min=a, max=b)
    return tensor

def trunc_normal_(tensor, mean=0.0, std=1.0, a=-2.0, b=2.0):
    with torch.no_grad():
        return _trunc_normal_(tensor, mean, std, a, b)

class DropPath(nn.Module):

    def __init__(self, drop_prob=None):
        super(DropPath, self).__init__()
        self.drop_prob = drop_prob

    def forward(self, x):
        return drop_path(x, self.drop_prob, self.training)

    def extra_repr(self):
        return 'p={}'.format(self.drop_prob)

class Mlp(nn.Module):

    def __init__(self, in_features, hidden_features=None, out_features=None, act_layer=nn.GELU, drop=0.0):
        super().__init__()
        out_features = out_features or in_features
        hidden_features = hidden_features or in_features
        self.fc1 = nn.Linear(in_features, hidden_features)
        self.act = act_layer()
        self.fc2 = nn.Linear(hidden_features, out_features)
        self.drop = nn.Dropout(drop)

    def forward(self, x):
        x = self.fc1(x)
        x = self.act(x)
        x = self.fc2(x)
        x = self.drop(x)
        return x

class Attention(nn.Module):

    def __init__(self, dim, num_heads=8, qkv_bias=False, qk_scale=None, attn_drop=0.0, proj_drop=0.0, attn_head_dim=None, flash_attention=False):
        super().__init__()
        self.num_heads = num_heads
        head_dim = dim // num_heads
        self.dim = dim
        self.flash_attention = flash_attention
        if attn_head_dim is not None:
            head_dim = attn_head_dim
        all_head_dim = head_dim * self.num_heads
        self.scale = qk_scale or head_dim ** (-0.5)
        self.qkv = nn.Linear(dim, all_head_dim * 3, bias=qkv_bias)
        self.attn_drop = nn.Dropout(attn_drop)
        self.proj = nn.Linear(all_head_dim, dim)
        self.proj_drop = nn.Dropout(proj_drop)

    def forward(self, x):
        B, N, C = x.shape
        qkv = self.qkv(x)
        qkv = qkv.reshape(B, N, 3, self.num_heads, -1).permute(2, 0, 3, 1, 4)
        q, k, v = (qkv[0], qkv[1], qkv[2])
        if not self.flash_attention:
            q = q * self.scale
            attn = q @ k.transpose(-2, -1)
            attn = attn.softmax(dim=-1)
            attn = self.attn_drop(attn)
            x = (attn @ v).transpose(1, 2).reshape(B, N, -1)
        else:
            out = scaled_dot_product_attention(q, k, v)
            x = out.transpose(1, 2).reshape(B, N, -1)
        x = self.proj(x)
        x = self.proj_drop(x)
        return x

class Block(nn.Module):

    def __init__(self, dim, num_heads, mlp_ratio=4.0, qkv_bias=False, qk_scale=None, drop=0.0, attn_drop=0.0, drop_path=0.0, act_layer=nn.GELU, norm_layer=nn.LayerNorm, attn_head_dim=None, flash_attention=False):
        super().__init__()
        self.norm1 = norm_layer(dim)
        self.attn = Attention(dim, num_heads=num_heads, qkv_bias=qkv_bias, qk_scale=qk_scale, attn_drop=attn_drop, proj_drop=drop, attn_head_dim=attn_head_dim, flash_attention=flash_attention)
        self.drop_path = DropPath(drop_path) if drop_path > 0.0 else nn.Identity()
        self.norm2 = norm_layer(dim)
        mlp_hidden_dim = int(dim * mlp_ratio)
        self.mlp = Mlp(in_features=dim, hidden_features=mlp_hidden_dim, act_layer=act_layer, drop=drop)

    def forward(self, x):
        x = x + self.drop_path(self.attn(self.norm1(x)))
        x = x + self.drop_path(self.mlp(self.norm2(x)))
        return x

class PatchEmbed(nn.Module):

    def __init__(self, img_size=224, patch_size=16, in_chans=3, embed_dim=768, ratio=1):
        super().__init__()
        img_size = to_2tuple(img_size)
        patch_size = to_2tuple(patch_size)
        num_patches = img_size[1] // patch_size[1] * (img_size[0] // patch_size[0]) * ratio ** 2
        self.patch_shape = (int(img_size[0] // patch_size[0] * ratio), int(img_size[1] // patch_size[1] * ratio))
        self.origin_patch_shape = (int(img_size[0] // patch_size[0]), int(img_size[1] // patch_size[1]))
        self.img_size = img_size
        self.patch_size = patch_size
        self.num_patches = num_patches
        self.proj = nn.Conv2d(in_chans, embed_dim, kernel_size=patch_size, stride=patch_size[0] // ratio, padding=4 + 2 * (ratio // 2 - 1))

    def forward(self, x, **kwargs):
        B, C, H, W = x.shape
        x = self.proj(x)
        Hp, Wp = (x.shape[2], x.shape[3])
        x = x.flatten(2).transpose(1, 2)
        return (x, (Hp, Wp))

class HybridEmbed(nn.Module):

    def __init__(self, backbone, img_size=224, feature_size=None, in_chans=3, embed_dim=768):
        super().__init__()
        assert isinstance(backbone, nn.Module)
        img_size = to_2tuple(img_size)
        self.img_size = img_size
        self.backbone = backbone
        if feature_size is None:
            with torch.no_grad():
                training = backbone.training
                if training:
                    backbone.eval()
                o = self.backbone(torch.zeros(1, in_chans, img_size[0], img_size[1]))[-1]
                feature_size = o.shape[-2:]
                feature_dim = o.shape[1]
                backbone.train(training)
        else:
            feature_size = to_2tuple(feature_size)
            feature_dim = self.backbone.feature_info.channels()[-1]
        self.num_patches = feature_size[0] * feature_size[1]
        self.proj = nn.Linear(feature_dim, embed_dim)

    def forward(self, x):
        x = self.backbone(x)[-1]
        x = x.flatten(2).transpose(1, 2)
        x = self.proj(x)
        return x

class ViT(nn.Module):

    def __init__(self, img_size=224, patch_size=16, in_chans=3, num_classes=80, embed_dim=768, depth=12, num_heads=12, mlp_ratio=4.0, qkv_bias=False, qk_scale=None, drop_rate=0.0, attn_drop_rate=0.0, drop_path_rate=0.0, hybrid_backbone=None, norm_layer=None, use_checkpoint=False, frozen_stages=-1, ratio=1, last_norm=True, patch_padding='pad', freeze_attn=False, freeze_ffn=False, flash_attention=False):
        super(ViT, self).__init__()
        norm_layer = norm_layer or partial(nn.LayerNorm, eps=1e-06)
        self.num_classes = num_classes
        self.num_features = self.embed_dim = embed_dim
        self.frozen_stages = frozen_stages
        self.use_checkpoint = use_checkpoint
        self.patch_padding = patch_padding
        self.freeze_attn = freeze_attn
        self.freeze_ffn = freeze_ffn
        self.depth = depth
        self.flash_attention = flash_attention
        if hybrid_backbone is not None:
            self.patch_embed = HybridEmbed(hybrid_backbone, img_size=img_size, in_chans=in_chans, embed_dim=embed_dim)
        else:
            self.patch_embed = PatchEmbed(img_size=img_size, patch_size=patch_size, in_chans=in_chans, embed_dim=embed_dim, ratio=ratio)
        num_patches = self.patch_embed.num_patches
        self.pos_embed = nn.Parameter(torch.zeros(1, num_patches + 1, embed_dim))
        dpr = [x.item() for x in torch.linspace(0, drop_path_rate, depth)]
        self.blocks = nn.ModuleList([Block(dim=embed_dim, num_heads=num_heads, mlp_ratio=mlp_ratio, qkv_bias=qkv_bias, qk_scale=qk_scale, drop=drop_rate, attn_drop=attn_drop_rate, drop_path=dpr[i], norm_layer=norm_layer, flash_attention=flash_attention) for i in range(depth)])
        self.last_norm = norm_layer(embed_dim) if last_norm else nn.Identity()
        if self.pos_embed is not None:
            trunc_normal_(self.pos_embed, std=0.02)
        self._freeze_stages()

    def _freeze_stages(self):
        if self.frozen_stages >= 0:
            self.patch_embed.eval()
            for param in self.patch_embed.parameters():
                param.requires_grad = False
        for i in range(1, self.frozen_stages + 1):
            m = self.blocks[i]
            m.eval()
            for param in m.parameters():
                param.requires_grad = False
        if self.freeze_attn:
            for i in range(0, self.depth):
                m = self.blocks[i]
                m.attn.eval()
                m.norm1.eval()
                for param in m.attn.parameters():
                    param.requires_grad = False
                for param in m.norm1.parameters():
                    param.requires_grad = False
        if self.freeze_ffn:
            self.pos_embed.requires_grad = False
            self.patch_embed.eval()
            for param in self.patch_embed.parameters():
                param.requires_grad = False
            for i in range(0, self.depth):
                m = self.blocks[i]
                m.mlp.eval()
                m.norm2.eval()
                for param in m.mlp.parameters():
                    param.requires_grad = False
                for param in m.norm2.parameters():
                    param.requires_grad = False

    def init_weights(self, pretrained=None):
        super().init_weights(pretrained, patch_padding=self.patch_padding)
        if pretrained is None:

            def _init_weights(m):
                if isinstance(m, nn.Linear):
                    trunc_normal_(m.weight, std=0.02)
                    if isinstance(m, nn.Linear) and m.bias is not None:
                        nn.init.constant_(m.bias, 0)
                elif isinstance(m, nn.LayerNorm):
                    nn.init.constant_(m.bias, 0)
                    nn.init.constant_(m.weight, 1.0)
            self.apply(_init_weights)

    def get_num_layers(self):
        return len(self.blocks)

    @torch.jit.ignore
    def no_weight_decay(self):
        return {'pos_embed', 'cls_token'}

    def forward_features(self, x):
        B, C, H, W = x.shape
        x, (Hp, Wp) = self.patch_embed(x)
        if self.pos_embed is not None:
            x = x + self.pos_embed[:, 1:] + self.pos_embed[:, :1]
        for blk in self.blocks:
            if self.use_checkpoint:
                x = checkpoint.checkpoint(blk, x)
            else:
                x = blk(x)
        x = self.last_norm(x)
        xp = x.permute(0, 2, 1).reshape(B, -1, Hp, Wp).contiguous()
        return xp

    def forward(self, x):
        x = self.forward_features(x)
        return x

    def train(self, mode=True):
        super().train(mode)
        self._freeze_stages()

def resize(input, size=None, scale_factor=None, mode='nearest', align_corners=None, warning=True):
    if warning:
        if size is not None and align_corners:
            input_h, input_w = tuple((int(x) for x in input.shape[2:]))
            output_h, output_w = tuple((int(x) for x in size))
            if output_h > input_h or output_w > output_h:
                if (output_h > 1 and output_w > 1 and (input_h > 1) and (input_w > 1)) and (output_h - 1) % (input_h - 1) and (output_w - 1) % (input_w - 1):
                    warnings.warn(f'When align_corners={align_corners}, the output would more aligned if input size {(input_h, input_w)} is `x+1` and out size {(output_h, output_w)} is `nx+1`')
    if isinstance(size, torch.Size):
        size = tuple((int(x) for x in size))
    return F.interpolate(input, size, scale_factor, mode, align_corners)

class TopdownHeatmapBaseHead(nn.Module):
    __metaclass__ = ABCMeta

    @abstractmethod
    def get_loss(self, **kwargs):
        ...

    @abstractmethod
    def get_accuracy(self, **kwargs):
        ...

    @abstractmethod
    def forward(self, **kwargs):
        ...

    @abstractmethod
    def inference_model(self, **kwargs):
        ...

    @staticmethod
    def _get_deconv_cfg(deconv_kernel):
        if deconv_kernel == 4:
            padding = 1
            output_padding = 0
        elif deconv_kernel == 3:
            padding = 1
            output_padding = 1
        elif deconv_kernel == 2:
            padding = 0
            output_padding = 0
        else:
            raise ValueError(f'Not supported num_kernels ({deconv_kernel}).')
        return (deconv_kernel, padding, output_padding)

class TopdownHeatmapSimpleHead(TopdownHeatmapBaseHead):

    def __init__(self, in_channels, out_channels, num_deconv_layers=3, num_deconv_filters=(256, 256, 256), num_deconv_kernels=(4, 4, 4), extra=None, in_index=0, input_transform=None, align_corners=False, loss_keypoint=None, train_cfg=None, test_cfg=None, upsample=0):
        super().__init__()
        self.in_channels = in_channels
        self.loss = loss_keypoint
        self.upsample = upsample
        self.train_cfg = {} if train_cfg is None else train_cfg
        self.test_cfg = {} if test_cfg is None else test_cfg
        self.target_type = self.test_cfg.get('target_type', 'GaussianHeatmap')
        self._init_inputs(in_channels, in_index, input_transform)
        self.in_index = in_index
        self.align_corners = align_corners
        if extra is not None and (not isinstance(extra, dict)):
            raise TypeError('extra should be dict or None.')
        if num_deconv_layers > 0:
            self.deconv_layers = self._make_deconv_layer(num_deconv_layers, num_deconv_filters, num_deconv_kernels)
        elif num_deconv_layers == 0:
            self.deconv_layers = nn.Identity()
        else:
            raise ValueError(f'num_deconv_layers ({num_deconv_layers}) should >= 0.')
        identity_final_layer = False
        if extra is not None and 'final_conv_kernel' in extra:
            assert extra['final_conv_kernel'] in [0, 1, 3]
            if extra['final_conv_kernel'] == 3:
                padding = 1
            elif extra['final_conv_kernel'] == 1:
                padding = 0
            else:
                identity_final_layer = True
            kernel_size = extra['final_conv_kernel']
        else:
            kernel_size = 1
            padding = 0
        if identity_final_layer:
            self.final_layer = nn.Identity()
        else:
            conv_channels = num_deconv_filters[-1] if num_deconv_layers > 0 else self.in_channels
            layers = []
            if extra is not None:
                num_conv_layers = extra.get('num_conv_layers', 0)
                num_conv_kernels = extra.get('num_conv_kernels', [1] * num_conv_layers)
                for i in range(num_conv_layers):
                    layers.append(nn.Conv2d(in_channels=conv_channels, out_channels=conv_channels, kernel_size=num_conv_kernels[i], stride=1, padding=(num_conv_kernels[i] - 1) // 2))
                    layers.append(nn.BatchNorm2d(conv_channels))
                    layers.append(nn.ReLU(inplace=True))
            layers.append(nn.Conv2d(in_channels=conv_channels, out_channels=out_channels, kernel_size=kernel_size, stride=1, padding=padding))
            if len(layers) > 1:
                self.final_layer = nn.Sequential(*layers)
            else:
                self.final_layer = layers[0]

    def forward(self, x):
        x = self._transform_inputs(x)
        x = self.deconv_layers(x)
        x = self.final_layer(x)
        return x

    def inference_model(self, x, flip_pairs=None):
        output = self.forward(x)
        output_heatmap = output.detach().cpu().numpy()
        return output_heatmap

    def _init_inputs(self, in_channels, in_index, input_transform):
        if input_transform is not None:
            assert input_transform in ['resize_concat', 'multiple_select']
        self.input_transform = input_transform
        self.in_index = in_index
        if input_transform is not None:
            assert isinstance(in_channels, (list, tuple))
            assert isinstance(in_index, (list, tuple))
            assert len(in_channels) == len(in_index)
            if input_transform == 'resize_concat':
                self.in_channels = sum(in_channels)
            else:
                self.in_channels = in_channels
        else:
            assert isinstance(in_channels, int)
            assert isinstance(in_index, int)
            self.in_channels = in_channels

    def _transform_inputs(self, inputs):
        if not isinstance(inputs, list):
            if self.upsample > 0:
                inputs = resize(input=F.relu(inputs), scale_factor=self.upsample, mode='bilinear', align_corners=self.align_corners)
            return inputs
        if self.input_transform == 'resize_concat':
            inputs = [inputs[i] for i in self.in_index]
            upsampled_inputs = [resize(input=x, size=inputs[0].shape[2:], mode='bilinear', align_corners=self.align_corners) for x in inputs]
            inputs = torch.cat(upsampled_inputs, dim=1)
        elif self.input_transform == 'multiple_select':
            inputs = [inputs[i] for i in self.in_index]
        else:
            inputs = inputs[self.in_index]
        return inputs

    def _make_deconv_layer(self, num_layers, num_filters, num_kernels):
        if num_layers != len(num_filters):
            error_msg = f'num_layers({num_layers}) != length of num_filters({len(num_filters)})'
            raise ValueError(error_msg)
        if num_layers != len(num_kernels):
            error_msg = f'num_layers({num_layers}) != length of num_kernels({len(num_kernels)})'
            raise ValueError(error_msg)
        layers = []
        for i in range(num_layers):
            kernel, padding, output_padding = self._get_deconv_cfg(num_kernels[i])
            planes = num_filters[i]
            layers.append(nn.ConvTranspose2d(in_channels=self.in_channels, out_channels=planes, kernel_size=kernel, stride=2, padding=padding, output_padding=output_padding, bias=False))
            layers.append(nn.BatchNorm2d(planes))
            layers.append(nn.ReLU(inplace=True))
            self.in_channels = planes
        return nn.Sequential(*layers)
IMAGE_SIZE = [192, 256]
HEATMAP_SIZE = [48, 64]
NUM_KEYPOINTS = 133
USE_UDP = False
MODEL_CFG = dict(backbone=dict(img_size=(256, 192), patch_size=16, embed_dim=1024, depth=24, num_heads=16, ratio=1, use_checkpoint=False, mlp_ratio=4, qkv_bias=True, drop_path_rate=0.3), keypoint_head=dict(in_channels=1024, num_deconv_layers=2, num_deconv_filters=(256, 256), num_deconv_kernels=(4, 4), extra=dict(final_conv_kernel=1), out_channels=NUM_KEYPOINTS))

class ViTPose(nn.Module):

    def __init__(self, flash_attention: bool=False, dtype: torch.dtype=torch.float32) -> None:
        super().__init__()
        self.dtype = dtype
        cfg = MODEL_CFG
        backbone_cfg = {k: v for k, v in cfg['backbone'].items()}
        head_cfg = {k: v for k, v in cfg['keypoint_head'].items()}
        if flash_attention:
            torch.backends.cuda.enable_flash_sdp(True)
            torch.backends.cuda.enable_math_sdp(False)
            torch.backends.cuda.enable_mem_efficient_sdp(False)
        self.backbone = ViT(**backbone_cfg, flash_attention=flash_attention).to(self.dtype)
        self.keypoint_head = TopdownHeatmapSimpleHead(**head_cfg).to(self.dtype)

    def forward_features(self, x):
        return self.backbone(x)

    def forward(self, x):
        features = self.forward_features(x.to(self.dtype))
        return self.keypoint_head(features)

def _resolve_weights_path(weights_path: Union[Path, str]) -> Path:
    path = Path(weights_path)
    if path.is_dir():
        path = path / VITPOSE_WEIGHTS_FILENAME
    if not path.is_file():
        raise FileNotFoundError(f'ViTPose+ large wholebody weights not found at {path}. Provide a checkpoint file or a directory containing {VITPOSE_WEIGHTS_FILENAME}.')
    return path

class ViTPoseFlash(nn.Module):
    NUM_KEYPOINTS = 133
    kinematic_tree = coco_wholebody

    def __init__(self, weights_path: Union[Path, str], dtype: torch.dtype=torch.float16, flash_attention: bool=True) -> None:
        super().__init__()
        self.image_size = IMAGE_SIZE
        self.use_udp = USE_UDP
        self.transforms = ComposeTransforms([BGR2RGB(), TopDownAffine(use_udp=self.use_udp), ToTensor(), NormalizeTensor()])
        self.model = ViTPose(flash_attention=flash_attention, dtype=dtype)
        checkpoint = torch.load(_resolve_weights_path(weights_path), map_location='cpu')
        self.model.load_state_dict(checkpoint)
        self.model.eval()

    @torch.no_grad()
    @torch.inference_mode()
    def forward(self, images: Union[np.ndarray, list[np.ndarray]]) -> Union[np.ndarray, list[np.ndarray]]:
        if self.training:
            self.eval()
        single_image = False
        if isinstance(images, list):
            if not images:
                return []
            if not all((isinstance(img, np.ndarray) for img in images)):
                raise TypeError('All elements in the list must be numpy arrays')
            batch = images
        elif isinstance(images, np.ndarray):
            batch = [images]
            single_image = True
        else:
            raise TypeError(f'Input must be a numpy array or a list of numpy arrays, not {type(images)}')
        for i, img in enumerate(batch):
            if img.ndim == 2 or (img.ndim == 3 and img.shape[2] == 1):
                batch[i] = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
        device = next(self.parameters()).device
        batch_results = []
        centers = []
        scales = []
        for img in batch:
            img_height, img_width = img.shape[:2]
            center, scale = _box2cs(self.image_size, [0, 0, img_width, img_height])
            centers.append(center)
            scales.append(scale)
            results = {'img': img, 'rotation': 0, 'center': center, 'scale': scale, 'image_size': np.array(self.image_size)}
            results = self.transforms(results)
            batch_results.append(results['img'])
        batch_tensor = torch.stack(batch_results).to(device)
        out = self.model(batch_tensor).cpu().numpy()
        points, maxvals = keypoints_from_heatmaps(out, center=np.stack(centers), scale=np.stack(scales), unbiased=False, post_process='default', kernel=11, valid_radius_factor=0.0546875, use_udp=self.use_udp, target_type='GaussianHeatmap')
        outputs = [np.concatenate((points[i], maxvals[i]), axis=-1) for i in range(len(batch))]
        if single_image:
            return outputs[0]
        return outputs
WEIGHTS_DIR = Path(__file__).parent / 'weights'
VITPOSE_WEIGHTS_FILENAME = 'splitted_vitpose+_large_coco_wholebody_half.pth'
CONF_THRESHOLD = 0.25
PERSON_CROP_PADDING = 1.25
PERSON_CLASS = 0
SPORTS_BALL_CLASS = 32
BAT_CLASS = 1

def expand_bbox_xyxy(bbox, frame_w, frame_h, factor=PERSON_CROP_PADDING):
    x1, y1, x2, y2 = bbox
    cx = (x1 + x2) / 2.0
    cy = (y1 + y2) / 2.0
    w = (x2 - x1) * factor
    h = (y2 - y1) * factor
    x1 = max(0.0, cx - w / 2.0)
    y1 = max(0.0, cy - h / 2.0)
    x2 = min(float(frame_w), cx + w / 2.0)
    y2 = min(float(frame_h), cy + h / 2.0)
    return [x1, y1, x2, y2]

def crop_frame(frame, bbox):
    x1, y1, x2, y2 = (int(round(v)) for v in bbox)
    x1 = max(0, x1)
    y1 = max(0, y1)
    x2 = min(frame.shape[1], x2)
    y2 = min(frame.shape[0], y2)
    if x2 <= x1 or y2 <= y1:
        return (None, (x1, y1))
    return (frame[y1:y2, x1:x2].copy(), (x1, y1))

def offset_keypoints(keypoints, origin):
    ox, oy = origin
    out = keypoints.copy()
    out[:, 0] += ox
    out[:, 1] += oy
    return out

def keypoints_to_list(keypoints):
    return keypoints.tolist()

def bbox_center_keypoint(bbox, confidence):
    x1, y1, x2, y2 = bbox
    cx = (x1 + x2) / 2.0
    cy = (y1 + y2) / 2.0
    return [[cx, cy, float(confidence)]]

def _check_weights():
    for name in ('yolo11m.pt', 'yolo11m_bat.pt', VITPOSE_WEIGHTS_FILENAME):
        path = WEIGHTS_DIR / name
        if not path.is_file():
            raise FileNotFoundError(f'Missing weight file: {path}')

def get_device():
    if not torch.cuda.is_available():
        return torch.device('cpu')
    try:
        probe = nn.Conv2d(3, 3, 1).cuda()
        probe(torch.zeros(1, 3, 32, 32, device='cuda'))
        return torch.device('cuda')
    except (RuntimeError, torch.AcceleratorError):
        return torch.device('cpu')

def process_frame(frame, frame_index, yolo_det, yolo_bat, vitpose, device, conf=CONF_THRESHOLD):
    frame_h, frame_w = frame.shape[:2]
    det_result = yolo_det(frame, device=device, verbose=False)[0]
    persons_meta = []
    crops = []
    origins = []
    balls = []
    if det_result.boxes is not None and len(det_result.boxes):
        boxes = det_result.boxes.xyxy.cpu().numpy()
        confs = det_result.boxes.conf.cpu().numpy()
        classes = det_result.boxes.cls.cpu().numpy().astype(int)
        for bbox, box_conf, cls_id in zip(boxes, confs, classes):
            if box_conf < conf:
                continue
            bbox_list = bbox.tolist()
            if cls_id == PERSON_CLASS:
                expanded = expand_bbox_xyxy(bbox_list, frame_w, frame_h)
                crop, origin = crop_frame(frame, expanded)
                if crop is None or crop.size == 0:
                    continue
                persons_meta.append({'class': 'person', 'bbox': expanded, 'confidence': float(box_conf)})
                crops.append(crop)
                origins.append(origin)
            elif cls_id == SPORTS_BALL_CLASS:
                balls.append({'class': 'ball', 'bbox': bbox_list, 'confidence': float(box_conf), 'keypoints': bbox_center_keypoint(bbox_list, box_conf)})
    persons = []
    if crops:
        keypoints_list = vitpose(crops)
        if not isinstance(keypoints_list, list):
            keypoints_list = [keypoints_list]
        for meta, kpts, origin in zip(persons_meta, keypoints_list, origins):
            kpts_full = offset_keypoints(kpts, origin)
            meta['keypoints'] = keypoints_to_list(kpts_full)
            persons.append(meta)
    bats = []
    bat_result = yolo_bat(frame, device=device, verbose=False)[0]
    if bat_result.boxes is not None and len(bat_result.boxes):
        boxes = bat_result.boxes.xyxy.cpu().numpy()
        confs = bat_result.boxes.conf.cpu().numpy()
        classes = bat_result.boxes.cls.cpu().numpy().astype(int)
        kpts_data = None
        if bat_result.keypoints is not None:
            kpts_data = bat_result.keypoints.data.cpu().numpy()
        for i, (bbox, box_conf, cls_id) in enumerate(zip(boxes, confs, classes)):
            if cls_id != BAT_CLASS or box_conf < conf:
                continue
            entry = {'class': 'bat', 'bbox': bbox.tolist(), 'confidence': float(box_conf), 'keypoints': []}
            if kpts_data is not None and i < len(kpts_data):
                entry['keypoints'] = kpts_data[i].tolist()
            bats.append(entry)
    return {'frame_index': frame_index, 'persons': persons, 'bats': bats, 'balls': balls}

def main():
    parser = argparse.ArgumentParser(description='Run single-view pose pipeline on a video.')
    parser.add_argument('video', type=Path, help='Path to input video file')
    args = parser.parse_args()
    video_path = args.video.resolve()
    if not video_path.is_file():
        raise FileNotFoundError(f'Video not found: {video_path}')
    _check_weights()
    device = get_device()
    yolo_det = YOLO(str(WEIGHTS_DIR / 'yolo11m.pt'))
    yolo_bat = YOLO(str(WEIGHTS_DIR / 'yolo11m_bat.pt'))
    vitpose = ViTPoseFlash(WEIGHTS_DIR).to(device)
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f'Failed to open video: {video_path}')
    results = []
    frame_index = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        results.append(process_frame(frame, frame_index, yolo_det, yolo_bat, vitpose, device))
        frame_index += 1
    cap.release()
    output_path = video_path.with_name(f'{video_path.stem}_results.json')
    with output_path.open('w') as f:
        json.dump(results, f, indent=2)
if __name__ == '__main__':
    main()

# 三模型訓練與 Vitis AI INT8 可行性（官方文件研究）

更新日期：2026-07-13

## 1. 結論先講

目前三個模型都可以嘗試做 INT8 quantization，但「能產生 INT8 模型」不等於「能完整跑在 PYNQ-ZU 的 DPUCZDX8G」。建議依下列順序處理：

1. `yolo11m.pt`（person / sports ball detect）：先做，成功機率最高。
2. `yolo11m_bat.pt`（bat pose，2 keypoints）：第二個做；Ultralytics 支援 pose training/export，但仍需以 Vitis AI compiler 實測 pose head 的 DPU partition。
3. ViTPose+ Large wholebody：可以訓練，也可送入 Vitis AI PyTorch quantizer 做實驗，但在 DPUCZDX8G 上屬高風險。官方資料沒有保證 ViTPose/ViT 能完整映射到這顆 CNN DPU；attention 中的 softmax 會落到 CPU，且官方曾列出的 ViT Model Zoo target 是 VCK5000，而非 DPUCZDX8G。

因此最穩健的第一個 deployment milestone 是：

```text
YOLO11s 或 YOLO11m float baseline
-> Vitis AI 3.5 Inspector
-> Vitis AI PTQ calibration
-> INT8 accuracy validation
-> exact arch.json compile
-> DPUCZDX8G board inference
-> 與 Host JSON golden result 比對
```

不要把現有 `yolo11m_int8.onnx` 當成已完成的 DPU 模型。Ultralytics 官方說明的 ONNX INT8 是 ONNX Runtime static PTQ；Vitis AI 對 DPU 使用 power-of-two quantization、operator partition 與 target-specific compile。最終還需要與實際 DPU 對應的 `.xmodel`。

## 2. 三種工作不要混在一起

| 工作 | 是否改模型權重 | 需要標註資料 | 目的 |
| --- | --- | --- | --- |
| FP32/FP16 training 或 fine-tuning | 是 | 是 | 讓模型學會 baseball domain、bat、keypoints |
| PTQ（Post-Training Quantization） | 不做一般反向傳播；以 calibration 決定 scale | 不一定需要 labels，但需要代表性影像；評估仍需要 labels | 把已訓練模型轉成 INT8 |
| QAT（Quantization-Aware Training） | 是 | 是 | PTQ accuracy 不足時，讓模型在 fake quantization 下繼續訓練 |

AMD 官方 PyTorch flow 明確分成 `calib`、`test`、`deploy`；官方建議一般 calibration 約使用 100--1000 張影像，完整 validation set 用於 accuracy evaluation。QAT 是 PTQ 無法達到精度要求時才考慮的下一步。

來源：[Vitis AI 3.5 PyTorch quantizer README](https://github.com/Xilinx/Vitis-AI/blob/v3.5/src/vai_quantizer/vai_q_pytorch/README.md)、[Running Quantization and Getting the Result](https://docs.amd.com/r/en-US/ug1414-vitis-ai/Running-Quantization-and-Getting-the-Result)、[PyTorch quantization overview](https://docs.amd.com/r/en-US/ug1414-vitis-ai/PyTorch)

## 3. 現有模型逐一判斷

### 3.1 YOLO11m detect：可訓練、可 PTQ，優先做

目前它是 COCO pretrained detector，pipeline 只取 class 0 `person` 與 class 32 `sports ball`。如果現有 COCO accuracy 已足夠，可以不重新訓練，直接用真實 baseball frames 做 PTQ calibration；若小球、遮擋或拍攝角度的 accuracy 不足，再以自有棒球資料 fine-tune。

Ultralytics 官方確認 YOLO11 detection 支援 train、val、export。Detection label 每個物件一行：

```text
class_id x_center y_center width height
```

座標都是相對影像寬高正規化到 0--1，class index 從 0 開始。Dataset YAML 定義 `path`、`train`、`val` 與 `names`。

來源：[YOLO11 supported tasks and modes](https://docs.ultralytics.com/models/yolo11/)、[Detection dataset format](https://docs.ultralytics.com/datasets/detect/)、[Train mode](https://docs.ultralytics.com/modes/train/)

最小 training 例子：

```python
from ultralytics import YOLO

model = YOLO("yolo11m.pt")
model.train(data="baseball_detect.yaml", epochs=100, imgsz=640, device=0)
model.val(data="baseball_detect.yaml", imgsz=640)
```

CLI 等價寫法：

```bash
yolo detect train model=yolo11m.pt data=baseball_detect.yaml epochs=100 imgsz=640 device=0
yolo detect val model=runs/detect/train/weights/best.pt data=baseball_detect.yaml imgsz=640
```

如果只想保留 person/ball 兩類，dataset 的 class 定義與 labels 必須一致；不能直接把原 COCO class 32 的數字寫進只有兩類的自訂 YAML。自訂兩類通常應重新映射為 `0: person`、`1: ball`。

### 3.2 YOLO11m bat pose：可訓練、可 PTQ，但要建立 pose labels

Ultralytics 官方確認 YOLO11-pose 支援 train、val、export。Pose dataset 必須在 YAML 中提供 `kpt_shape`。目前球棒模型每個 bat 有兩個 keypoints，建議固定語意為：

```text
keypoint 0 = handle end
keypoint 1 = barrel end
```

不要把兩端標成沒有固定順序，否則同一外觀會出現互相衝突的 supervision。若使用 visibility，單一物件 label 為：

```text
class_id x_center y_center width height x0 y0 v0 x1 y1 v1
```

其中 bbox 與 keypoint 座標皆正規化到 0--1。可見性維度依 Ultralytics pose 格式放在每個點後面。Bat-only YAML 範例：

```yaml
path: datasets/baseball_bat_pose
train: images/train
val: images/val

kpt_shape: [2, 3]
flip_idx: [0, 1]

names:
  0: bat

kpt_names:
  0:
    - handle_end
    - barrel_end
```

`handle_end` 與 `barrel_end` 在水平翻轉後仍是相同語意，因此 `flip_idx` 應保持 `[0, 1]`。若 dataset 同時保留 `ball`、`bat` 兩類，需確認所有類別的 pose label shape 符合相同 `kpt_shape`；為簡化模型與標註，建議 bat pose 模型只訓練 `bat`，球仍由第一個 detector 輸出。

來源：[Pose dataset format and `kpt_shape`](https://docs.ultralytics.com/datasets/pose/)、[Pose task training/export](https://docs.ultralytics.com/tasks/pose/)、[PoseTrainer official source reference](https://docs.ultralytics.com/reference/models/yolo/pose/train/)

從現有 checkpoint 繼續 fine-tune：

```python
from ultralytics import YOLO

model = YOLO("single_view_pipeline/weights/yolo11m_bat.pt")
model.train(data="baseball_bat_pose.yaml", epochs=100, imgsz=640, device=0)
model.val(data="baseball_bat_pose.yaml", imgsz=640)
```

若現有 checkpoint 無法與新 dataset class/keypoint shape 相容，改從官方 pose checkpoint 初始化：

```python
model = YOLO("yolo11m-pose.pt")
model.train(data="baseball_bat_pose.yaml", epochs=100, imgsz=640, device=0)
```

### 3.3 ViTPose+ Large wholebody：可訓練；DPU 部署風險高

目前 local wrapper 是 `256x192` person crop、ViT-L backbone（embed dim 1024、24 blocks、16 attention heads）加兩層 deconvolution heatmap head，輸出 133 張 heatmaps。這與 official ViTPose+ Large WholeBody 方向一致，但 `single_view_pipeline/main.py` 是 inference wrapper，不是完整 training framework。

官方 ViTPose repo 的 wholebody 模型也是 `256x192`，並提供 ViTPose++-L WholeBody config/weight；官方訓練方式建立在 PyTorch 1.9、MMCV 1.3.9 與 repo 內的 MMPose fork：

```bash
bash tools/dist_train.sh <CONFIG_PATH> <NUM_GPUS> \
  --cfg-options model.pretrained=<PRETRAINED_PATH> --seed 0

bash tools/dist_test.sh <CONFIG_PATH> <CHECKPOINT_PATH> <NUM_GPUS>

# ViTPose++ pretrained checkpoint 需先重組
python tools/model_split.py --source <PRETRAINED_PATH>
```

來源：[ViTPose/ViTPose++ official repository](https://github.com/ViTAE-Transformer/ViTPose)、[official wholebody results/config links](https://github.com/ViTAE-Transformer/ViTPose#wholebody-dataset)

實務上要準備 COCO-WholeBody 相容的 133-keypoint annotations，並保留 top-down person bbox/crop flow。現有 `splitted_vitpose+_large_coco_wholebody_half.pth` 是已拆分的 inference state dict；它不能替代 dataset、training config、optimizer state 與 validation pipeline。若只是 baseball domain adaptation，應從 official WholeBody config 和 pretrained checkpoint fine-tune，再將輸出的 checkpoint 轉成目前 wrapper 可載入的 key layout。

量化方面，Vitis AI PyTorch quantizer 可以對可 trace 的 PyTorch module 做 PTQ/QAT；但官方要求 model forward 只包含推論、float model 先通過 `torch.jit.trace`，並以 Inspector 查 target operator assignment。ViTPose 的前處理、heatmap decode/argmax、座標回映應留在 model graph 外。

來源：[vai_q_pytorch model prerequisites](https://github.com/Xilinx/Vitis-AI/blob/v3.5/src/vai_quantizer/vai_q_pytorch/README.md#model-pre-requirements-for-quantizer)

ViTPose 在 DPUCZDX8G 的主要風險：

- AMD 把 DPUCZDX8G 定位為 Zynq UltraScale+ 的 CNN DPU；其 operator support 依 DPU type、ISA 與配置而變，超出限制的 op 會被分到 CPU。
- AMD 的 PyTorch operator table明確指出 `softmax` 只會編譯為 CPU implementation。ViT self-attention 每個 block 都包含 softmax，因而有大量 CPU/DPU partition 與搬移風險。
- DPU 表雖說 MatMul/FC 可轉成 conv2d，但這不代表整個 transformer block（LayerNorm、reshape/transpose、attention softmax 等）可以完整融合到 DPU。
- AMD Vitis AI 2.0 release note 將新增的 ViT Model Zoo models 明確列為 VCK5000 target，不能把它外推為 DPUCZDX8G 支援證明。

來源：[DPU operator support and partition rule](https://docs.amd.com/r/en-US/ug1414-vitis-ai/Supported-Operators-and-DPU-Limitations)、[DPUCZDX8G operator limits](https://docs.amd.com/r/en-US/ug1414-vitis-ai/Currently-Supported-Operators)、[PyTorch operators: softmax is CPU](https://docs.amd.com/r/2.5-English/ug1414-vitis-ai/Operators-Supported-by-PyTorch)、[Vitis AI official releases: ViT models on VCK5000](https://github.com/Xilinx/Vitis-AI/releases/tag/v2.0)

工程判斷：ViTPose INT8「量化實驗」可以做，但在 Inspector/compile report 證明 DPU coverage 之前，不應承諾它能在 PYNQ-ZU 高效執行。若 coverage 很差，優先評估較小、以 CNN 為主且 compiler 已證明的 wholebody pose architecture，而不是直接投入 ViTPose-L QAT。

## 4. Ultralytics INT8 export 能做什麼、不能做什麼

目前 Ultralytics 官方 API：

```python
from ultralytics import YOLO

model = YOLO("path/to/best.pt")
model.export(
    format="onnx",
    quantize=8,
    data="baseball_detect.yaml",
    fraction=1.0,
    imgsz=640,
    batch=1,
    dynamic=False,
)
```

官方說明：ONNX INT8 使用 ONNX Runtime static quantization；`data` 是 calibration dataset，`fraction` 控制使用比例。舊參數 `int8=True` 已被 `quantize=8` 取代但仍可轉送。來源：[Ultralytics export quantization options](https://docs.ultralytics.com/modes/export/#quantization-options)、[ONNX integration](https://docs.ultralytics.com/integrations/onnx/)

這個 export 適合做：

- 驗證 graph 能否匯出。
- 用 ONNX Runtime 比較 FP32/INT8 accuracy 與 raw output。
- 及早發現 dynamic shape、unsupported op 或 postprocess graph 問題。

它不能單獨證明：

- DPUCZDX8G 能接受該量化規格。
- 全 graph 都會分配到 DPU。
- `.xmodel` 能成功 compile。
- board runtime fingerprint 與 compile target 相符。
- 板端 latency/throughput 達標。

因此 repo 既有 `scripts/export_yolo11m_int8_smoke.py` 與 `yolo11m_int8.onnx` 應繼續稱為 export/PTQ smoke artifact，而非 final DPU artifact。

## 5. PYNQ-ZU 的正式 Vitis AI INT8 流程

### 5.1 固定工具版本與 exact target

對目前規劃的 DPUCZDX8G，官方 compatibility table 顯示 Vitis AI 3.5 對齊 Vivado/Vitis/PetaLinux 2023.1，DPUCZDX8G IP 4.1（mature/not updated），tested Linux kernel 6.1。不要混用 2020.2 bitstream、3.5 compiler 與另一版 runtime。

來源：[Vitis AI 3.5 IP and Tool Version Compatibility](https://xilinx.github.io/Vitis-AI/3.5/html/docs/reference/version_compatibility.html)

Vitis AI 3.5 的官方 PyTorch Docker environment 是 Python 3.8、PyTorch 1.13、torchvision 0.14；官方 quantizer README 支援的 PyTorch 上限是 2.0。這與目前 Host `.venv` 的新 PyTorch stack 不應混在同一環境，應使用獨立 Vitis AI 3.5 Docker/conda environment。

來源：[vai_q_pytorch supported versions and Docker environment](https://github.com/Xilinx/Vitis-AI/blob/v3.5/src/vai_quantizer/vai_q_pytorch/README.md#supported-and-limitation)

### 5.2 定義 graph boundary

每個模型只量化 neural network forward：

```text
Host/PL preprocessing
-> fixed-shape tensor
-> quantized model forward
-> raw outputs
-> CPU postprocess/NMS/heatmap decode/JSON
```

對 YOLO，letterbox、BGR/RGB、NCHW/NHWC、normalization、NMS 應有明確 contract。對 ViTPose，person crop/affine/normalize 與 133 heatmap decode 應留在 graph 外。這也符合 AMD 對 `forward` 只放模型推論、pre/postprocess 外移的要求。

### 5.3 先 Inspector，再 PTQ

在 official Vitis AI PyTorch flow 中先確認模型可 `torch.jit.trace`，再用 Inspector 指定 exact target/fingerprint。Inspector 的用途是顯示每個 op 分配到 DPU 或 CPU，以及不能映射的原因。

來源：[Vitis AI PyTorch Inspector prerequisites](https://github.com/Xilinx/Vitis-AI/blob/v3.5/src/vai_quantizer/vai_q_pytorch/README.md#model-pre-requirements-for-quantizer)、[Supported Operators and DPU Limitations](https://docs.amd.com/r/en-US/ug1414-vitis-ai/Supported-Operators-and-DPU-Limitations)

### 5.4 用代表性資料做 PTQ calibration

Calibration data 必須符合實際 stage 的輸入分布：

- YOLO detector：真實棒球影片的完整 frame，涵蓋室內外、亮度、距離、小球、遮擋與 motion blur。
- Bat pose：同樣使用實際完整 frame，但要包含不同角度、球棒尺寸、揮棒模糊與遮擋。
- ViTPose：必須餵「經同一個 person detector、1.25 bbox expansion、同一 affine/normalize」後的 person crops；只拿完整 frame 校正會得到錯誤分布。

PTQ calibration 不應用純 random tensor作為最終結果。AMD API 允許 random/None 做 quick test，但正式 static quantization 是由 calibration inputs 計算每層 activation parameters。Vitis DPU 要使用 power-of-two method（`MinMSE` 或 `NonOverflow`）。

來源：[vai_q_onnx static quantization API](https://docs.amd.com/r/en-US/ug1414-vitis-ai/Quantizing-Using-the-vai_q_onnx-API)、[vai_q_onnx usage](https://docs.amd.com/r/en-US/ug1414-vitis-ai/vai_q_onnx-Usage)

AMD 說 DPU deployment 使用 signed quantization，並提醒單純 `[0,1]` unsigned-scaled input 會浪費 signed dynamic range。這是一般量化建議，不代表可以直接改掉 YOLO/ViTPose preprocessing；任何 normalization 變更都必須同步訓練/驗證，否則會改變模型語意。來源：[Vitis AI quantization overview](https://docs.amd.com/r/en-US/ug1414-vitis-ai/Overview/)

### 5.5 評估完整 validation set

每個模型至少保留：

```text
float metric
INT8 simulated metric
absolute drop
per-class / per-keypoint drop
raw-output numerical comparison
```

YOLO detect 看 box mAP50-95、precision、recall與 person/ball per-class AP；bat pose 同時看 box mAP 與 pose mAP，並額外計算兩端點 pixel error；ViTPose 看 wholebody AP，並拆 body/foot/face/hand AP。只有 calibration log 的 loss/accuracy 沒有意義，AMD 官方要求 `test` 階段再評估 quantized accuracy。

### 5.6 匯出並用 exact `arch.json` compile

Vitis AI PyTorch 官方流程：

```bash
python <quant_script>.py --quant_mode calib --subset_len 200
python <quant_script>.py --quant_mode test
python <quant_script>.py --quant_mode test --subset_len 1 --batch_size 1 --deploy
```

Deploy export 要求 batch size 1，會產生供 compiler 使用的 quantized XIR `.xmodel`。接著：

```bash
vai_c_xir \
  -x /path/to/quantized.xmodel \
  -a /path/to/exact_arch.json \
  -o /path/to/compiled \
  -n model_name
```

來源：[vai_q_pytorch quick start](https://github.com/Xilinx/Vitis-AI/blob/v3.5/src/vai_quantizer/vai_q_pytorch/README.md#quick-start-in-docker-environment)、[Compiling for DPU](https://docs.amd.com/r/en-US/ug1414-vitis-ai/Compiling-for-DPU)、[VAI_C arch/fingerprint rules](https://docs.amd.com/r/en-US/ug1414-vitis-ai/VAI_C-Usage)

`arch.json` 必須來自實際 DPU hardware design。AMD 說 fingerprint 是 DPU configuration 的唯一識別，runtime 會用它確認模型與板上 DPU target 相符；不能因為晶片都是 Zynq UltraScale+ 就任意拿 ZCU102 的 `arch.json` 當最終檔案。

## 6. PTQ 不夠時怎麼做 QAT

Vitis AI PyTorch QAT 的核心官方 API 是：

```python
from pytorch_nndct import QatProcessor

qat_processor = QatProcessor(model, example_inputs, bitwidth=8)
trainable_model = qat_processor.trainable_model()

# 用原本 training loop 訓練 trainable_model

deployable_model = qat_processor.to_deployable(trainable_model, "qat_result")
```

轉 deployable model 後，需在 CPU 以 batch 1 至少 forward 一次，再 `export_xmodel()`。來源：[vai_q_pytorch QAT official example](https://github.com/Xilinx/Vitis-AI/blob/v3.5/src/vai_quantizer/vai_q_pytorch/README.md#finetune-quantized-model)

但目前不建議第一步就對 YOLO11/ViTPose 寫 QAT：

1. 先確認 float graph 可 trace、Inspector coverage 與 compiler 能通過。
2. 先量 PTQ accuracy drop。
3. 只有 PTQ accuracy 超出容許值、且 DPU coverage 已證明足夠，才把 NNDCT QAT 接進原 training loop。

Ultralytics 的 `model.train()` 是模型訓練 API；Ultralytics `model.export(quantize=8)` 是 PTQ export。它不是 Vitis AI QAT。把 `QatProcessor` 接進 Ultralytics trainer 需要額外 integration，不能只加一個 CLI flag。

## 7. 建議的實際執行順序與成功標準

### Milestone A：資料與 float baseline

1. 建立 baseball detect dataset 與 bat pose dataset。
2. 分割 train/val/test 時，以影片或場次分組，避免相鄰 frames 同時落入 train 與 val 造成 leakage。
3. 評估現有三個 checkpoints 的 float metrics。

成功標準：label schema 經抽樣視覺化；float metrics 可重現；preprocess/output contract 固定。

### Milestone B：YOLO11 detect DPU gate

1. 優先用 `YOLO11s`，再測 `YOLO11m`。
2. 以 Vitis AI Inspector 檢查 exact DPU target。
3. PTQ 100--1000 張代表性影像，完整 val 評估。
4. compile 成 target `.xmodel`，檢查 CPU/DPU subgraphs。
5. 板端 VART smoke，與 Host raw output/decoded JSON 比對。

成功標準：compile 無致命 unsupported op；INT8 accuracy drop 在專案自訂門檻內；板端 fingerprint 相符；輸出與 golden reference 在容許誤差內；實測 latency 記錄包含 preprocess、DPU、postprocess。

### Milestone C：bat pose

沿用同一流程，但 acceptance metric 必須包含兩端點誤差與 keypoint miss rate，不能只看 bbox mAP。

### Milestone D：ViTPose feasibility gate

1. 只先跑 trace + Inspector，不立即 QAT。
2. 記錄 attention/LayerNorm/softmax/reshape/transpose 與 deconv head 的 DPU/CPU assignment。
3. 若 CPU subgraphs 多或 tensor handoff 成本高，先停止 ViTPose-L deployment；評估 smaller/CNN-friendly wholebody model。
4. 只有 DPU coverage 與 memory footprint 可接受，才做 PTQ accuracy 與後續 QAT。

成功標準：不是「產生 INT8 checkpoint」，而是 compiler report、實際 subgraph placement、板端 peak memory 與 end-to-end latency 都有證據。

## 8. 官方來源總表

### Ultralytics

- [YOLO11 model/task support](https://docs.ultralytics.com/models/yolo11/)
- [Train mode](https://docs.ultralytics.com/modes/train/)
- [Detection dataset format](https://docs.ultralytics.com/datasets/detect/)
- [Pose task](https://docs.ultralytics.com/tasks/pose/)
- [Pose dataset format](https://docs.ultralytics.com/datasets/pose/)
- [Export and INT8 options](https://docs.ultralytics.com/modes/export/)
- [ONNX integration](https://docs.ultralytics.com/integrations/onnx/)

### AMD Vitis AI 3.5

- [Version compatibility](https://xilinx.github.io/Vitis-AI/3.5/html/docs/reference/version_compatibility.html)
- [Vitis AI User Guide UG1414](https://docs.amd.com/r/en-US/ug1414-vitis-ai)
- [vai_q_pytorch official README/source](https://github.com/Xilinx/Vitis-AI/blob/v3.5/src/vai_quantizer/vai_q_pytorch/README.md)
- [Running PyTorch quantization](https://docs.amd.com/r/en-US/ug1414-vitis-ai/Running-Quantization-and-Getting-the-Result)
- [vai_q_onnx static quantization API](https://docs.amd.com/r/en-US/ug1414-vitis-ai/Quantizing-Using-the-vai_q_onnx-API)
- [Compiling for DPU](https://docs.amd.com/r/en-US/ug1414-vitis-ai/Compiling-for-DPU)
- [VAI_C usage and fingerprint](https://docs.amd.com/r/en-US/ug1414-vitis-ai/VAI_C-Usage)
- [Supported operators and DPU limitations](https://docs.amd.com/r/en-US/ug1414-vitis-ai/Supported-Operators-and-DPU-Limitations)
- [DPUCZDX8G typical operator limits](https://docs.amd.com/r/en-US/ug1414-vitis-ai/Currently-Supported-Operators)
- [PyTorch operator mapping table](https://docs.amd.com/r/2.5-English/ug1414-vitis-ai/Operators-Supported-by-PyTorch)

### ViTPose

- [ViTPose/ViTPose++ official repository](https://github.com/ViTAE-Transformer/ViTPose)
- [COCO-WholeBody official repository](https://github.com/jin-s13/COCO-WholeBody)

## 9. 最終判定

| 模型 | 訓練可行 | INT8 PTQ 可嘗試 | DPUCZDX8G 判定 |
| --- | --- | --- | --- |
| YOLO11m detect | 是，Ultralytics official train | 是 | 中等可行；需 Inspector + compile + board proof |
| YOLO11m bat pose | 是，需 2-keypoint pose labels | 是 | 中等風險；pose head 需實際 compiler proof |
| ViTPose+ Large wholebody | 是，應用 official ViTPose/MMPose training flow | 是，PyTorch quantizer/QAT 可實驗 | 高風險；softmax CPU、transformer partition 與 memory/latency 未證明 |

最推薦做法是先完成 YOLO11s/YOLO11m detect 的 Vitis AI PTQ 與板端 `.xmodel`，再處理 bat pose，最後才決定 ViTPose 是否值得移植。這個順序能最早回答真正的硬體問題：不是「能不能把權重存成 INT8」，而是「exact DPU 能不能高比例執行、精度是否可接受、端到端是否更快」。

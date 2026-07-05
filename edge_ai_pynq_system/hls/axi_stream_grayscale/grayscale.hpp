#ifndef AXI_STREAM_GRAYSCALE_HPP
#define AXI_STREAM_GRAYSCALE_HPP

#include <ap_axi_sdata.h>
#include <hls_stream.h>

typedef ap_axiu<24, 1, 1, 1> axis_rgb_t;

void axi_stream_grayscale(hls::stream<axis_rgb_t> &video_in, hls::stream<axis_rgb_t> &video_out, int pixel_count);

#endif

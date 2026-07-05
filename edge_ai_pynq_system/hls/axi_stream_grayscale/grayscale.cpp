#include "grayscale.hpp"

void axi_stream_grayscale(hls::stream<axis_rgb_t> &video_in, hls::stream<axis_rgb_t> &video_out, int pixel_count) {
#pragma HLS INTERFACE axis port=video_in
#pragma HLS INTERFACE axis port=video_out
#pragma HLS INTERFACE s_axilite port=pixel_count bundle=control
#pragma HLS INTERFACE s_axilite port=return bundle=control

    for (int i = 0; i < pixel_count; ++i) {
#pragma HLS PIPELINE II=1
        axis_rgb_t in_word = video_in.read();
        ap_uint<24> pixel = in_word.data;
        ap_uint<8> r = pixel.range(23, 16);
        ap_uint<8> g = pixel.range(15, 8);
        ap_uint<8> b = pixel.range(7, 0);
        ap_uint<8> y = (77 * r + 150 * g + 29 * b) >> 8;

        axis_rgb_t out_word = in_word;
        out_word.data = (ap_uint<24>(y) << 16) | (ap_uint<24>(y) << 8) | y;
        video_out.write(out_word);
    }
}

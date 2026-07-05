#include "grayscale.hpp"

#include <iostream>

static ap_uint<24> pack_rgb(ap_uint<8> r, ap_uint<8> g, ap_uint<8> b) {
    return (ap_uint<24>(r) << 16) | (ap_uint<24>(g) << 8) | b;
}

static ap_uint<8> expected_y(ap_uint<8> r, ap_uint<8> g, ap_uint<8> b) {
    return (77 * r + 150 * g + 29 * b) >> 8;
}

int main() {
    hls::stream<axis_rgb_t> video_in;
    hls::stream<axis_rgb_t> video_out;

    const int n = 4;
    ap_uint<8> r[n] = {255, 0, 0, 40};
    ap_uint<8> g[n] = {0, 255, 0, 50};
    ap_uint<8> b[n] = {0, 0, 255, 60};

    for (int i = 0; i < n; ++i) {
        axis_rgb_t word;
        word.data = pack_rgb(r[i], g[i], b[i]);
        word.keep = 0x7;
        word.user = (i == 0) ? 1 : 0;
        word.last = (i == n - 1) ? 1 : 0;
        word.id = 0;
        word.dest = 0;
        video_in.write(word);
    }

    axi_stream_grayscale(video_in, video_out, n);

    for (int i = 0; i < n; ++i) {
        axis_rgb_t out = video_out.read();
        ap_uint<8> y = expected_y(r[i], g[i], b[i]);
        ap_uint<24> expected = pack_rgb(y, y, y);
        if (out.data != expected) {
            std::cerr << "data mismatch at " << i << std::endl;
            return 1;
        }
        if (out.keep != 0x7 || out.user != ((i == 0) ? 1 : 0) || out.last != ((i == n - 1) ? 1 : 0)) {
            std::cerr << "sideband mismatch at " << i << std::endl;
            return 1;
        }
    }

    return 0;
}

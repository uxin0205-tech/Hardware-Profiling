`timescale 1ns/1ps

module phase1_mvp_top #(
    parameter SRC_WIDTH = 1920,
    parameter SRC_HEIGHT = 1080,
    parameter OUT_WIDTH = 640,
    parameter OUT_HEIGHT = 640,
    parameter TDATA_WIDTH = 24,
    parameter FRAME_COUNT = 2,
    parameter TENSOR_SIZE_BYTES = 1228800,
    parameter DPU_LATENCY = 16
) (
    input  wire        clk,
    input  wire        rst,
    output wire        source_done,
    output wire [31:0] source_checker_errors,
    output wire [31:0] preprocess_checker_errors,
    output wire [31:0] formatter_errors,
    output wire [31:0] buffer_errors,
    output wire [31:0] completed_frames,
    output wire [31:0] consumed_frames,
    output wire [2:0]  dbg_buf0_state,
    output wire [2:0]  dbg_buf1_state
);

    wire [TDATA_WIDTH-1:0] src_tdata;
    wire src_tvalid;
    wire src_tready;
    wire src_tuser;
    wire src_tlast;
    wire [31:0] src_frame_id;

    wire [TDATA_WIDTH-1:0] prep_tdata;
    wire prep_tvalid;
    wire prep_tready;
    wire prep_tuser;
    wire prep_tlast;

    wire write_valid;
    wire write_ready;
    wire [31:0] write_addr_offset;
    wire [7:0] write_data;
    wire write_last;
    wire [31:0] write_frame_id;
    wire [31:0] write_abs_addr;

    wire dpu_buffer_valid;
    wire dpu_buffer_ready;
    wire [0:0] dpu_buffer_id;
    wire [31:0] dpu_base_addr;
    wire [31:0] dpu_frame_id;
    wire dpu_consume_done;
    wire [0:0] dpu_consume_buffer_id;
    wire [31:0] unused_source_frames;
    wire [31:0] unused_preprocess_frames;

    axis_frame_generator #(
        .FRAME_WIDTH(SRC_WIDTH),
        .FRAME_HEIGHT(SRC_HEIGHT),
        .TDATA_WIDTH(TDATA_WIDTH),
        .FRAME_COUNT(FRAME_COUNT)
    ) u_source (
        .clk(clk),
        .rst(rst),
        .m_axis_tdata(src_tdata),
        .m_axis_tvalid(src_tvalid),
        .m_axis_tready(src_tready),
        .m_axis_tuser(src_tuser),
        .m_axis_tlast(src_tlast),
        .frame_id(src_frame_id),
        .done(source_done)
    );

    axis_protocol_checker #(
        .FRAME_WIDTH(SRC_WIDTH),
        .FRAME_HEIGHT(SRC_HEIGHT),
        .TDATA_WIDTH(TDATA_WIDTH)
    ) u_source_checker (
        .clk(clk),
        .rst(rst),
        .s_axis_tdata(src_tdata),
        .s_axis_tvalid(src_tvalid),
        .s_axis_tready(src_tready),
        .s_axis_tuser(src_tuser),
        .s_axis_tlast(src_tlast),
        .error_count(source_checker_errors),
        .frame_count(unused_source_frames)
    );

    preprocess_stub #(
        .IN_WIDTH(SRC_WIDTH),
        .IN_HEIGHT(SRC_HEIGHT),
        .OUT_WIDTH(OUT_WIDTH),
        .OUT_HEIGHT(OUT_HEIGHT),
        .TDATA_WIDTH(TDATA_WIDTH)
    ) u_preprocess (
        .clk(clk),
        .rst(rst),
        .s_axis_tdata(src_tdata),
        .s_axis_tvalid(src_tvalid),
        .s_axis_tready(src_tready),
        .s_axis_tuser(src_tuser),
        .s_axis_tlast(src_tlast),
        .m_axis_tdata(prep_tdata),
        .m_axis_tvalid(prep_tvalid),
        .m_axis_tready(prep_tready),
        .m_axis_tuser(prep_tuser),
        .m_axis_tlast(prep_tlast)
    );

    axis_protocol_checker #(
        .FRAME_WIDTH(OUT_WIDTH),
        .FRAME_HEIGHT(OUT_HEIGHT),
        .TDATA_WIDTH(TDATA_WIDTH)
    ) u_preprocess_checker (
        .clk(clk),
        .rst(rst),
        .s_axis_tdata(prep_tdata),
        .s_axis_tvalid(prep_tvalid),
        .s_axis_tready(prep_tready),
        .s_axis_tuser(prep_tuser),
        .s_axis_tlast(prep_tlast),
        .error_count(preprocess_checker_errors),
        .frame_count(unused_preprocess_frames)
    );

    tensor_formatter_stub #(
        .FRAME_WIDTH(OUT_WIDTH),
        .FRAME_HEIGHT(OUT_HEIGHT),
        .TDATA_WIDTH(TDATA_WIDTH),
        .TENSOR_SIZE_BYTES(TENSOR_SIZE_BYTES),
        .LAYOUT_NHWC(1)
    ) u_formatter (
        .clk(clk),
        .rst(rst),
        .s_axis_tdata(prep_tdata),
        .s_axis_tvalid(prep_tvalid),
        .s_axis_tready(prep_tready),
        .s_axis_tuser(prep_tuser),
        .s_axis_tlast(prep_tlast),
        .write_valid(write_valid),
        .write_ready(write_ready),
        .write_addr_offset(write_addr_offset),
        .write_data(write_data),
        .write_last(write_last),
        .frame_id(write_frame_id),
        .error_count(formatter_errors)
    );

    double_buffer_manager #(
        .TENSOR_SIZE_BYTES(TENSOR_SIZE_BYTES)
    ) u_buffers (
        .clk(clk),
        .rst(rst),
        .write_valid(write_valid),
        .write_ready(write_ready),
        .write_addr_offset(write_addr_offset),
        .write_data(write_data),
        .write_last(write_last),
        .write_frame_id(write_frame_id),
        .write_abs_addr(write_abs_addr),
        .dpu_buffer_valid(dpu_buffer_valid),
        .dpu_buffer_ready(dpu_buffer_ready),
        .dpu_buffer_id(dpu_buffer_id),
        .dpu_base_addr(dpu_base_addr),
        .dpu_frame_id(dpu_frame_id),
        .dpu_consume_done(dpu_consume_done),
        .dpu_consume_buffer_id(dpu_consume_buffer_id),
        .completed_frames(completed_frames),
        .error_count(buffer_errors),
        .dbg_buf0_state(dbg_buf0_state),
        .dbg_buf1_state(dbg_buf1_state)
    );

    dummy_dpu_consumer #(
        .CONSUME_LATENCY_CYCLES(DPU_LATENCY)
    ) u_dpu (
        .clk(clk),
        .rst(rst),
        .buffer_valid(dpu_buffer_valid),
        .buffer_ready(dpu_buffer_ready),
        .buffer_id(dpu_buffer_id),
        .base_addr(dpu_base_addr),
        .frame_id(dpu_frame_id),
        .consume_done(dpu_consume_done),
        .consume_buffer_id(dpu_consume_buffer_id),
        .consumed_frames(consumed_frames)
    );

endmodule

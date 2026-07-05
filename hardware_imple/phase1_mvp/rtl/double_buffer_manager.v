`timescale 1ns/1ps

module double_buffer_manager #(
    parameter TENSOR_SIZE_BYTES = 1228800,
    parameter BUFFER0_BASE = 32'h0000_0000,
    parameter BUFFER1_BASE = 32'h0014_0000
) (
    input  wire        clk,
    input  wire        rst,
    input  wire        write_valid,
    output wire        write_ready,
    input  wire [31:0] write_addr_offset,
    input  wire [7:0]  write_data,
    input  wire        write_last,
    input  wire [31:0] write_frame_id,
    output wire [31:0] write_abs_addr,
    output reg         dpu_buffer_valid,
    input  wire        dpu_buffer_ready,
    output reg  [0:0]  dpu_buffer_id,
    output reg  [31:0] dpu_base_addr,
    output reg  [31:0] dpu_frame_id,
    input  wire        dpu_consume_done,
    input  wire [0:0]  dpu_consume_buffer_id,
    output reg  [31:0] completed_frames,
    output reg  [31:0] error_count,
    output wire [2:0]  dbg_buf0_state,
    output wire [2:0]  dbg_buf1_state
);

    localparam ST_FREE       = 3'd0;
    localparam ST_WRITING    = 3'd1;
    localparam ST_READY      = 3'd2;
    localparam ST_CONSUMING  = 3'd3;
    localparam ST_POST       = 3'd4;

    reg [2:0] buf_state [0:1];
    reg [31:0] buf_frame_id [0:1];
    reg active_write;
    reg active_buf;

    wire has_free;
    wire selected_free_buf;
    wire write_fire;
    assign has_free = (buf_state[0] == ST_FREE) || (buf_state[1] == ST_FREE);
    assign selected_free_buf = (buf_state[0] == ST_FREE) ? 1'b0 : 1'b1;
    assign write_ready = active_write || has_free;
    assign write_fire = write_valid && write_ready;
    assign write_abs_addr = ((active_write ? active_buf : selected_free_buf) == 1'b0 ? BUFFER0_BASE : BUFFER1_BASE) + write_addr_offset;
    assign dbg_buf0_state = buf_state[0];
    assign dbg_buf1_state = buf_state[1];

    always @(posedge clk) begin
        if (rst) begin
            buf_state[0] <= ST_FREE;
            buf_state[1] <= ST_FREE;
            buf_frame_id[0] <= 0;
            buf_frame_id[1] <= 0;
            active_write <= 0;
            active_buf <= 0;
            dpu_buffer_valid <= 0;
            dpu_buffer_id <= 0;
            dpu_base_addr <= 0;
            dpu_frame_id <= 0;
            completed_frames <= 0;
            error_count <= 0;
        end else begin
            if (buf_state[0] == ST_POST) begin
                buf_state[0] <= ST_FREE;
                completed_frames <= completed_frames + 1;
            end
            if (buf_state[1] == ST_POST) begin
                buf_state[1] <= ST_FREE;
                completed_frames <= completed_frames + 1;
            end

            if (write_fire) begin
                if (!active_write) begin
                    active_write <= 1'b1;
                    active_buf <= selected_free_buf;
                    if (buf_state[selected_free_buf] != ST_FREE) begin
                        error_count <= error_count + 1;
                        $display("DBM_ERROR: write selected non-free buffer");
                    end
                    buf_state[selected_free_buf] <= ST_WRITING;
                    buf_frame_id[selected_free_buf] <= write_frame_id;
                end
                if (write_addr_offset >= TENSOR_SIZE_BYTES) begin
                    error_count <= error_count + 1;
                    $display("DBM_ERROR: write address out of tensor bounds");
                end
                if (write_last) begin
                    buf_state[active_write ? active_buf : selected_free_buf] <= ST_READY;
                    active_write <= 1'b0;
                end
            end

            if (!dpu_buffer_valid) begin
                if (buf_state[0] == ST_READY) begin
                    dpu_buffer_valid <= 1'b1;
                    dpu_buffer_id <= 1'b0;
                    dpu_base_addr <= BUFFER0_BASE;
                    dpu_frame_id <= buf_frame_id[0];
                end else if (buf_state[1] == ST_READY) begin
                    dpu_buffer_valid <= 1'b1;
                    dpu_buffer_id <= 1'b1;
                    dpu_base_addr <= BUFFER1_BASE;
                    dpu_frame_id <= buf_frame_id[1];
                end
            end

            if (dpu_buffer_valid && dpu_buffer_ready) begin
                if (buf_state[dpu_buffer_id] != ST_READY) begin
                    error_count <= error_count + 1;
                    $display("DBM_ERROR: DPU consumed non-ready buffer");
                end
                buf_state[dpu_buffer_id] <= ST_CONSUMING;
                dpu_buffer_valid <= 1'b0;
            end

            if (dpu_consume_done) begin
                if (buf_state[dpu_consume_buffer_id] != ST_CONSUMING) begin
                    error_count <= error_count + 1;
                    $display("DBM_ERROR: consume done for non-consuming buffer");
                end else begin
                    buf_state[dpu_consume_buffer_id] <= ST_POST;
                end
            end
        end
    end

endmodule

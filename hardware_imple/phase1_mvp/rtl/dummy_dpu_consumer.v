`timescale 1ns/1ps

module dummy_dpu_consumer #(
    parameter CONSUME_LATENCY_CYCLES = 16
) (
    input  wire        clk,
    input  wire        rst,
    input  wire        buffer_valid,
    output wire        buffer_ready,
    input  wire [0:0]  buffer_id,
    input  wire [31:0] base_addr,
    input  wire [31:0] frame_id,
    output reg         consume_done,
    output reg  [0:0]  consume_buffer_id,
    output reg  [31:0] consumed_frames
);

    reg busy;
    reg [31:0] latency_count;
    reg [0:0] active_buffer_id;

    assign buffer_ready = !busy;

    always @(posedge clk) begin
        if (rst) begin
            busy <= 0;
            latency_count <= 0;
            active_buffer_id <= 0;
            consume_done <= 0;
            consume_buffer_id <= 0;
            consumed_frames <= 0;
        end else begin
            consume_done <= 1'b0;
            if (!busy && buffer_valid) begin
                busy <= 1'b1;
                latency_count <= CONSUME_LATENCY_CYCLES;
                active_buffer_id <= buffer_id;
            end else if (busy) begin
                if (latency_count == 0) begin
                    busy <= 1'b0;
                    consume_done <= 1'b1;
                    consume_buffer_id <= active_buffer_id;
                    consumed_frames <= consumed_frames + 1;
                end else begin
                    latency_count <= latency_count - 1;
                end
            end
        end
    end

endmodule

`timescale 1ns/1ps

module tensor_formatter_stub #(
    parameter FRAME_WIDTH = 640,
    parameter FRAME_HEIGHT = 640,
    parameter TDATA_WIDTH = 24,
    parameter TENSOR_SIZE_BYTES = 1228800,
    parameter LAYOUT_NHWC = 1
) (
    input  wire                   clk,
    input  wire                   rst,
    input  wire [TDATA_WIDTH-1:0] s_axis_tdata,
    input  wire                   s_axis_tvalid,
    output wire                   s_axis_tready,
    input  wire                   s_axis_tuser,
    input  wire                   s_axis_tlast,
    output reg                    write_valid,
    input  wire                   write_ready,
    output reg  [31:0]            write_addr_offset,
    output reg  [7:0]             write_data,
    output reg                    write_last,
    output reg  [31:0]            frame_id,
    output reg  [31:0]            error_count
);

    reg [23:0] pixel_hold;
    reg        pixel_last_hold;
    reg        pixel_valid;
    reg [1:0]  byte_index;
    reg [31:0] pixel_x;
    reg [31:0] pixel_y;
    reg [31:0] byte_count;

    wire write_fire;
    wire input_fire;
    assign write_fire = write_valid && write_ready;
    assign s_axis_tready = !pixel_valid && (!write_valid || write_ready);
    assign input_fire = s_axis_tvalid && s_axis_tready;

    task load_write_byte;
        input [23:0] pix;
        input [1:0] idx;
        input [31:0] addr;
        begin
            if (idx == 0) write_data <= pix[23:16];
            else if (idx == 1) write_data <= pix[15:8];
            else write_data <= pix[7:0];
            write_addr_offset <= addr;
            write_last <= (addr == TENSOR_SIZE_BYTES - 1);
            write_valid <= 1'b1;
        end
    endtask

    always @(posedge clk) begin
        if (rst) begin
            pixel_hold <= 0;
            pixel_last_hold <= 0;
            pixel_valid <= 0;
            byte_index <= 0;
            pixel_x <= 0;
            pixel_y <= 0;
            byte_count <= 0;
            write_valid <= 0;
            write_addr_offset <= 0;
            write_data <= 0;
            write_last <= 0;
            frame_id <= 0;
            error_count <= 0;
        end else begin
            if (write_fire) begin
                if (write_addr_offset >= TENSOR_SIZE_BYTES) begin
                    error_count <= error_count + 1;
                    $display("FORMATTER_ERROR: write address overflow at %0t", $time);
                end

                if (byte_index == 2) begin
                    write_valid <= 1'b0;
                    pixel_valid <= 1'b0;
                    byte_index <= 0;
                    byte_count <= byte_count + 1;

                    if (pixel_x == FRAME_WIDTH - 1) begin
                        if (!pixel_last_hold && pixel_y < FRAME_HEIGHT) begin
                            error_count <= error_count + 1;
                            $display("FORMATTER_ERROR: missing TLAST at output line end");
                        end
                        pixel_x <= 0;
                        if (pixel_y == FRAME_HEIGHT - 1) begin
                            pixel_y <= 0;
                            byte_count <= 0;
                            frame_id <= frame_id + 1;
                        end else begin
                            pixel_y <= pixel_y + 1;
                        end
                    end else begin
                        pixel_x <= pixel_x + 1;
                    end
                end else begin
                    byte_index <= byte_index + 1;
                    byte_count <= byte_count + 1;
                    load_write_byte(pixel_hold, byte_index + 1, byte_count + 1);
                end
            end

            if (!pixel_valid && input_fire) begin
                if (LAYOUT_NHWC != 1) begin
                    error_count <= error_count + 1;
                    $display("FORMATTER_ERROR: only NHWC layout implemented");
                end
                if (s_axis_tuser && !(pixel_x == 0 && pixel_y == 0)) begin
                    error_count <= error_count + 1;
                    $display("FORMATTER_ERROR: unexpected TUSER");
                end
                pixel_hold <= s_axis_tdata[23:0];
                pixel_last_hold <= s_axis_tlast;
                pixel_valid <= 1'b1;
                byte_index <= 0;
                load_write_byte(s_axis_tdata[23:0], 0, byte_count);
            end
        end
    end

endmodule

`timescale 1ns/1ps

module axis_protocol_checker #(
    parameter FRAME_WIDTH = 1920,
    parameter FRAME_HEIGHT = 1080,
    parameter TDATA_WIDTH = 24
) (
    input  wire                   clk,
    input  wire                   rst,
    input  wire [TDATA_WIDTH-1:0] s_axis_tdata,
    input  wire                   s_axis_tvalid,
    input  wire                   s_axis_tready,
    input  wire                   s_axis_tuser,
    input  wire                   s_axis_tlast,
    output reg  [31:0]            error_count,
    output reg  [31:0]            frame_count
);

    reg [31:0] x_count;
    reg [31:0] y_count;
    reg        need_sof;
    reg        prev_stalled;
    reg [TDATA_WIDTH-1:0] prev_data;
    reg        prev_user;
    reg        prev_last;

    wire handshake;
    assign handshake = s_axis_tvalid && s_axis_tready;

    task add_error;
        input [8*96-1:0] msg;
        begin
            error_count <= error_count + 1;
            $display("AXIS_CHECK_ERROR: %0s time=%0t x=%0d y=%0d", msg, $time, x_count, y_count);
        end
    endtask

    always @(posedge clk) begin
        if (rst) begin
            x_count      <= 0;
            y_count      <= 0;
            need_sof     <= 1'b1;
            prev_stalled <= 1'b0;
            prev_data    <= 0;
            prev_user    <= 0;
            prev_last    <= 0;
            error_count  <= 0;
            frame_count  <= 0;
        end else begin
            if (prev_stalled && s_axis_tvalid && !s_axis_tready) begin
                if (s_axis_tdata !== prev_data || s_axis_tuser !== prev_user || s_axis_tlast !== prev_last) begin
                    add_error("payload changed while TVALID high and TREADY low");
                end
            end

            if (s_axis_tvalid && !s_axis_tready) begin
                prev_stalled <= 1'b1;
                prev_data    <= s_axis_tdata;
                prev_user    <= s_axis_tuser;
                prev_last    <= s_axis_tlast;
            end else begin
                prev_stalled <= 1'b0;
            end

            if (handshake) begin
                if (need_sof && !s_axis_tuser) begin
                    add_error("first transaction after reset/frame must assert TUSER");
                end
                if (s_axis_tuser && !(x_count == 0 && y_count == 0)) begin
                    add_error("TUSER asserted away from first pixel of frame");
                end
                if (!s_axis_tuser && x_count == 0 && y_count == 0 && need_sof) begin
                    add_error("missing TUSER at first pixel of frame");
                end
                if (s_axis_tlast != (x_count == FRAME_WIDTH - 1)) begin
                    add_error("TLAST does not match line end");
                end

                need_sof <= 1'b0;
                if (x_count == FRAME_WIDTH - 1) begin
                    x_count <= 0;
                    if (y_count == FRAME_HEIGHT - 1) begin
                        y_count <= 0;
                        frame_count <= frame_count + 1;
                        need_sof <= 1'b1;
                    end else begin
                        y_count <= y_count + 1;
                    end
                end else begin
                    x_count <= x_count + 1;
                end
            end
        end
    end

endmodule

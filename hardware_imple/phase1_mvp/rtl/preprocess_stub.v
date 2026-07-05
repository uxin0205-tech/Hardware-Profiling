`timescale 1ns/1ps

module preprocess_stub #(
    parameter IN_WIDTH = 1920,
    parameter IN_HEIGHT = 1080,
    parameter OUT_WIDTH = 640,
    parameter OUT_HEIGHT = 640,
    parameter TDATA_WIDTH = 24
) (
    input  wire                   clk,
    input  wire                   rst,
    input  wire [TDATA_WIDTH-1:0] s_axis_tdata,
    input  wire                   s_axis_tvalid,
    output wire                   s_axis_tready,
    input  wire                   s_axis_tuser,
    input  wire                   s_axis_tlast,
    output reg  [TDATA_WIDTH-1:0] m_axis_tdata,
    output reg                    m_axis_tvalid,
    input  wire                   m_axis_tready,
    output reg                    m_axis_tuser,
    output reg                    m_axis_tlast
);

    reg [31:0] out_x;
    reg [31:0] out_y;
    reg        emitting;

    wire out_handshake;
    wire in_handshake;
    assign out_handshake = m_axis_tvalid && m_axis_tready;
    assign s_axis_tready = !emitting && (!m_axis_tvalid || m_axis_tready);
    assign in_handshake = s_axis_tvalid && s_axis_tready;

    task set_out_pixel;
        input [31:0] x;
        input [31:0] y;
        begin
            if (TDATA_WIDTH == 24) begin
                m_axis_tdata <= {8'h55, y[7:0], x[7:0]};
            end else begin
                m_axis_tdata <= {{(TDATA_WIDTH-24){1'b0}}, 8'h55, y[7:0], x[7:0]};
            end
            m_axis_tuser <= (x == 0 && y == 0);
            m_axis_tlast <= (x == OUT_WIDTH - 1);
        end
    endtask

    always @(posedge clk) begin
        if (rst) begin
            out_x <= 0;
            out_y <= 0;
            emitting <= 0;
            m_axis_tdata <= 0;
            m_axis_tvalid <= 0;
            m_axis_tuser <= 0;
            m_axis_tlast <= 0;
        end else begin
            if (!emitting && in_handshake && s_axis_tuser) begin
                emitting <= 1'b1;
                out_x <= 0;
                out_y <= 0;
                m_axis_tvalid <= 1'b1;
                set_out_pixel(0, 0);
            end else if (out_handshake) begin
                if (out_x == OUT_WIDTH - 1) begin
                    out_x <= 0;
                    if (out_y == OUT_HEIGHT - 1) begin
                        out_y <= 0;
                        emitting <= 1'b0;
                        m_axis_tvalid <= 1'b0;
                        m_axis_tuser <= 1'b0;
                        m_axis_tlast <= 1'b0;
                    end else begin
                        out_y <= out_y + 1;
                        set_out_pixel(0, out_y + 1);
                    end
                end else begin
                    out_x <= out_x + 1;
                    set_out_pixel(out_x + 1, out_y);
                end
            end
        end
    end

endmodule

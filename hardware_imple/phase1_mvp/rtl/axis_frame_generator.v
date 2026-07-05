`timescale 1ns/1ps

module axis_frame_generator #(
    parameter FRAME_WIDTH = 1920,
    parameter FRAME_HEIGHT = 1080,
    parameter TDATA_WIDTH = 24,
    parameter FRAME_COUNT = 2
) (
    input  wire                     clk,
    input  wire                     rst,
    output reg  [TDATA_WIDTH-1:0]   m_axis_tdata,
    output reg                      m_axis_tvalid,
    input  wire                     m_axis_tready,
    output reg                      m_axis_tuser,
    output reg                      m_axis_tlast,
    output reg  [31:0]              frame_id,
    output reg                      done
);

    reg [31:0] x_count;
    reg [31:0] y_count;
    reg [31:0] frames_sent;

    wire handshake;
    assign handshake = m_axis_tvalid && m_axis_tready;

    task set_pixel;
        input [31:0] x;
        input [31:0] y;
        input [31:0] f;
        begin
            if (TDATA_WIDTH == 24) begin
                m_axis_tdata <= {f[7:0], y[7:0], x[7:0]};
            end else begin
                m_axis_tdata <= {{(TDATA_WIDTH-24){1'b0}}, f[7:0], y[7:0], x[7:0]};
            end
            m_axis_tuser <= (x == 0 && y == 0);
            m_axis_tlast <= (x == FRAME_WIDTH - 1);
        end
    endtask

    always @(posedge clk) begin
        if (rst) begin
            x_count       <= 0;
            y_count       <= 0;
            frames_sent   <= 0;
            frame_id      <= 0;
            done          <= 0;
            m_axis_tvalid <= 0;
            m_axis_tdata  <= 0;
            m_axis_tuser  <= 0;
            m_axis_tlast  <= 0;
        end else begin
            if (!done && !m_axis_tvalid) begin
                m_axis_tvalid <= 1'b1;
                set_pixel(x_count, y_count, frames_sent);
                frame_id <= frames_sent;
            end

            if (handshake) begin
                if (x_count == FRAME_WIDTH - 1) begin
                    x_count <= 0;
                    if (y_count == FRAME_HEIGHT - 1) begin
                        y_count <= 0;
                        frames_sent <= frames_sent + 1;
                        frame_id <= frames_sent + 1;
                        if (frames_sent + 1 >= FRAME_COUNT) begin
                            done <= 1'b1;
                            m_axis_tvalid <= 1'b0;
                            m_axis_tuser <= 1'b0;
                            m_axis_tlast <= 1'b0;
                        end else begin
                            set_pixel(0, 0, frames_sent + 1);
                        end
                    end else begin
                        y_count <= y_count + 1;
                        set_pixel(0, y_count + 1, frames_sent);
                    end
                end else begin
                    x_count <= x_count + 1;
                    set_pixel(x_count + 1, y_count, frames_sent);
                end
            end
        end
    end

endmodule

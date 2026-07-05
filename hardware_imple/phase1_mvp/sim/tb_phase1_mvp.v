`timescale 1ns/1ps

module tb_phase1_mvp;
    reg clk;
    reg rst_src;
    reg rst_top;
    reg rst_bad;
    integer tb_errors;
    integer i;
    integer timeout;
    integer captured_bad_axis_errors;

    initial begin
        clk = 0;
        forever #5 clk = ~clk;
    end

    task report_fail;
        input [8*128-1:0] msg;
        begin
            tb_errors = tb_errors + 1;
            $display("TB_ERROR: %0s time=%0t", msg, $time);
        end
    endtask

    task wait_cycles;
        input integer cycles;
        integer j;
        begin
            for (j = 0; j < cycles; j = j + 1) begin
                @(posedge clk);
            end
        end
    endtask

    /* Defender path: real generator plus checker under random and long backpressure. */
    wire [23:0] src_tdata;
    wire src_tvalid;
    reg  src_tready;
    wire src_tuser;
    wire src_tlast;
    wire [31:0] src_frame_id;
    wire src_done;
    wire [31:0] src_check_errors;
    wire [31:0] src_check_frames;

    axis_frame_generator #(
        .FRAME_WIDTH(5),
        .FRAME_HEIGHT(3),
        .TDATA_WIDTH(24),
        .FRAME_COUNT(4)
    ) u_src (
        .clk(clk),
        .rst(rst_src),
        .m_axis_tdata(src_tdata),
        .m_axis_tvalid(src_tvalid),
        .m_axis_tready(src_tready),
        .m_axis_tuser(src_tuser),
        .m_axis_tlast(src_tlast),
        .frame_id(src_frame_id),
        .done(src_done)
    );

    axis_protocol_checker #(
        .FRAME_WIDTH(5),
        .FRAME_HEIGHT(3),
        .TDATA_WIDTH(24)
    ) u_src_check (
        .clk(clk),
        .rst(rst_src),
        .s_axis_tdata(src_tdata),
        .s_axis_tvalid(src_tvalid),
        .s_axis_tready(src_tready),
        .s_axis_tuser(src_tuser),
        .s_axis_tlast(src_tlast),
        .error_count(src_check_errors),
        .frame_count(src_check_frames)
    );

    /* Attacker path: intentionally bad AXIS source, expected to be caught. */
    reg [23:0] bad_tdata;
    reg bad_tvalid;
    reg bad_tready;
    reg bad_tuser;
    reg bad_tlast;
    wire [31:0] bad_axis_errors;
    wire [31:0] bad_axis_frames;

    axis_protocol_checker #(
        .FRAME_WIDTH(4),
        .FRAME_HEIGHT(2),
        .TDATA_WIDTH(24)
    ) u_bad_axis_check (
        .clk(clk),
        .rst(rst_bad),
        .s_axis_tdata(bad_tdata),
        .s_axis_tvalid(bad_tvalid),
        .s_axis_tready(bad_tready),
        .s_axis_tuser(bad_tuser),
        .s_axis_tlast(bad_tlast),
        .error_count(bad_axis_errors),
        .frame_count(bad_axis_frames)
    );

    /* Integrated Phase 1 MVP path. */
    wire top_source_done;
    wire [31:0] top_source_errors;
    wire [31:0] top_preprocess_errors;
    wire [31:0] top_formatter_errors;
    wire [31:0] top_buffer_errors;
    wire [31:0] top_completed_frames;
    wire [31:0] top_consumed_frames;
    wire [2:0] top_buf0_state;
    wire [2:0] top_buf1_state;

    phase1_mvp_top #(
        .SRC_WIDTH(4),
        .SRC_HEIGHT(3),
        .OUT_WIDTH(4),
        .OUT_HEIGHT(3),
        .TDATA_WIDTH(24),
        .FRAME_COUNT(4),
        .TENSOR_SIZE_BYTES(36),
        .DPU_LATENCY(80)
    ) u_top (
        .clk(clk),
        .rst(rst_top),
        .source_done(top_source_done),
        .source_checker_errors(top_source_errors),
        .preprocess_checker_errors(top_preprocess_errors),
        .formatter_errors(top_formatter_errors),
        .buffer_errors(top_buffer_errors),
        .completed_frames(top_completed_frames),
        .consumed_frames(top_consumed_frames),
        .dbg_buf0_state(top_buf0_state),
        .dbg_buf1_state(top_buf1_state)
    );

    /* Attacker path: bad DBM accesses, expected to be caught. */
    reg bad_write_valid;
    wire bad_write_ready;
    reg [31:0] bad_write_addr_offset;
    reg [7:0] bad_write_data;
    reg bad_write_last;
    reg [31:0] bad_write_frame_id;
    wire [31:0] bad_write_abs_addr;
    wire bad_dpu_buffer_valid;
    reg bad_dpu_buffer_ready;
    wire [0:0] bad_dpu_buffer_id;
    wire [31:0] bad_dpu_base_addr;
    wire [31:0] bad_dpu_frame_id;
    reg bad_dpu_consume_done;
    reg [0:0] bad_dpu_consume_buffer_id;
    wire [31:0] bad_completed_frames;
    wire [31:0] bad_dbm_errors;
    wire [2:0] bad_buf0_state;
    wire [2:0] bad_buf1_state;

    double_buffer_manager #(
        .TENSOR_SIZE_BYTES(8)
    ) u_bad_dbm (
        .clk(clk),
        .rst(rst_bad),
        .write_valid(bad_write_valid),
        .write_ready(bad_write_ready),
        .write_addr_offset(bad_write_addr_offset),
        .write_data(bad_write_data),
        .write_last(bad_write_last),
        .write_frame_id(bad_write_frame_id),
        .write_abs_addr(bad_write_abs_addr),
        .dpu_buffer_valid(bad_dpu_buffer_valid),
        .dpu_buffer_ready(bad_dpu_buffer_ready),
        .dpu_buffer_id(bad_dpu_buffer_id),
        .dpu_base_addr(bad_dpu_base_addr),
        .dpu_frame_id(bad_dpu_frame_id),
        .dpu_consume_done(bad_dpu_consume_done),
        .dpu_consume_buffer_id(bad_dpu_consume_buffer_id),
        .completed_frames(bad_completed_frames),
        .error_count(bad_dbm_errors),
        .dbg_buf0_state(bad_buf0_state),
        .dbg_buf1_state(bad_buf1_state)
    );

    task drive_bad_axis_pixel;
        input [23:0] data;
        input user;
        input last;
        begin
            bad_tdata = data;
            bad_tuser = user;
            bad_tlast = last;
            bad_tvalid = 1'b1;
            wait_cycles(1);
            bad_tvalid = 1'b0;
            bad_tuser = 1'b0;
            bad_tlast = 1'b0;
            wait_cycles(1);
        end
    endtask

    initial begin
        tb_errors = 0;
        src_tready = 0;
        bad_tdata = 0;
        bad_tvalid = 0;
        bad_tready = 1;
        bad_tuser = 0;
        bad_tlast = 0;
        bad_write_valid = 0;
        bad_write_addr_offset = 0;
        bad_write_data = 0;
        bad_write_last = 0;
        bad_write_frame_id = 0;
        bad_dpu_buffer_ready = 0;
        bad_dpu_consume_done = 0;
        bad_dpu_consume_buffer_id = 0;

        rst_src = 1;
        rst_top = 1;
        rst_bad = 1;
        wait_cycles(5);
        rst_src = 0;
        rst_bad = 0;

        $display("TEST: standalone AXIS generator/checker with random and long backpressure");
        for (i = 0; i < 250 && !src_done; i = i + 1) begin
            if (i >= 30 && i < 45) begin
                @(negedge clk);
                src_tready = 1'b0;
            end else begin
                @(negedge clk);
                src_tready = ($random % 4) != 0;
            end
            @(posedge clk);
        end
        if (!src_done) report_fail("standalone source did not complete");
        if (src_check_errors != 0) report_fail("standalone AXIS checker found unexpected errors");
        if (src_check_frames != 4) report_fail("standalone AXIS checker frame count mismatch");

        $display("TEST: reset during standalone frame");
        rst_src = 1;
        src_tready = 0;
        wait_cycles(4);
        rst_src = 0;
        src_tready = 1;
        wait_cycles(8);
        rst_src = 1;
        wait_cycles(3);
        rst_src = 0;
        for (i = 0; i < 250 && !src_done; i = i + 1) begin
            src_tready = 1'b1;
            wait_cycles(1);
        end
        if (src_check_errors != 0) report_fail("reset recovery caused standalone AXIS errors");

        $display("TEST: attacker injects TUSER/TLAST mistakes and expects checker errors");
        rst_bad = 1;
        wait_cycles(3);
        rst_bad = 0;
        drive_bad_axis_pixel(24'h000001, 1'b0, 1'b0); /* missing reset SOF */
        drive_bad_axis_pixel(24'h000002, 1'b1, 1'b0); /* illegal mid-line TUSER */
        drive_bad_axis_pixel(24'h000003, 1'b0, 1'b1); /* early TLAST */
        wait_cycles(5);
        captured_bad_axis_errors = bad_axis_errors;
        if (captured_bad_axis_errors == 0) report_fail("bad AXIS stream was not detected");

        $display("TEST: attacker injects DBM illegal consume and address overflow");
        rst_bad = 1;
        wait_cycles(3);
        rst_bad = 0;
        bad_dpu_consume_done = 1'b1;
        bad_dpu_consume_buffer_id = 1'b0;
        wait_cycles(1);
        bad_dpu_consume_done = 1'b0;
        bad_write_valid = 1'b1;
        bad_write_addr_offset = 32'd9;
        bad_write_last = 1'b1;
        bad_write_frame_id = 32'd99;
        wait_cycles(1);
        bad_write_valid = 1'b0;
        bad_write_last = 1'b0;
        wait_cycles(5);
        if (bad_dbm_errors == 0) report_fail("bad DBM access was not detected");

        $display("TEST: integrated Phase 1 MVP with reset during active frame and slow DPU");
        rst_top = 1;
        wait_cycles(5);
        rst_top = 0;
        wait_cycles(25);
        rst_top = 1;
        wait_cycles(4);
        if (top_buf0_state != 0 || top_buf1_state != 0) begin
            report_fail("buffers did not return to free during reset");
        end
        rst_top = 0;

        timeout = 0;
        while (top_completed_frames < 4 && timeout < 5000) begin
            wait_cycles(1);
            timeout = timeout + 1;
        end
        if (timeout >= 5000) report_fail("integrated top timed out");
        if (top_source_errors != 0) report_fail("top source checker errors");
        if (top_preprocess_errors != 0) report_fail("top preprocess checker errors");
        if (top_formatter_errors != 0) report_fail("top formatter errors");
        if (top_buffer_errors != 0) report_fail("top buffer manager errors");
        if (top_completed_frames != 4) report_fail("top completed frame count mismatch");
        if (top_consumed_frames != 4) report_fail("top consumed frame count mismatch");

        $display("SUMMARY: src_errors=%0d prep_errors=%0d fmt_errors=%0d buf_errors=%0d completed=%0d consumed=%0d",
                 top_source_errors, top_preprocess_errors, top_formatter_errors, top_buffer_errors,
                 top_completed_frames, top_consumed_frames);
        $display("SUMMARY: expected_bad_axis_errors=%0d expected_bad_dbm_errors=%0d",
                 captured_bad_axis_errors, bad_dbm_errors);

        if (tb_errors == 0) begin
            $display("PHASE1_MVP_PASS");
        end else begin
            $display("PHASE1_MVP_FAIL error_count=%0d", tb_errors);
        end
        $finish;
    end

endmodule

set root [file normalize [file join [file dirname [info script]] ".."]]
set sim_dir [file join $root "reports" "xsim_work"]
file mkdir $sim_dir
cd $sim_dir

set rtl_files [list \
  [file join $root "rtl" "axis_frame_generator.v"] \
  [file join $root "rtl" "axis_protocol_checker.v"] \
  [file join $root "rtl" "preprocess_stub.v"] \
  [file join $root "rtl" "tensor_formatter_stub.v"] \
  [file join $root "rtl" "double_buffer_manager.v"] \
  [file join $root "rtl" "dummy_dpu_consumer.v"] \
  [file join $root "rtl" "phase1_mvp_top.v"] \
  [file join $root "sim" "tb_phase1_mvp.v"] \
]

xvlog --incr --relax {*}$rtl_files
xelab --incr --relax tb_phase1_mvp -snapshot tb_phase1_mvp
xsim tb_phase1_mvp -runall -log [file join $root "reports" "phase1_xsim.log"]

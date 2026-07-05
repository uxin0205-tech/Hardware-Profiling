set phase1_part "xczu7ev-ffvc1156-2-e"
if {![info exists phase1_project_dir]} {
  set phase1_project_dir "./vivado/phase1_ip_bd"
}

set script_dir [file dirname [info script]]
if {![info exists phase1_root_dir]} {
  set root_dir [file normalize [file join $script_dir ".."]]
} else {
  set root_dir [file normalize $phase1_root_dir]
}
set project_dir [file normalize [file join $root_dir $phase1_project_dir]]
file mkdir $project_dir

create_project -force phase1_ip_bd $project_dir -part $phase1_part
create_bd_design phase1_ip_bd

proc must_connect_intf {a b} {
  puts "CONNECT_INTF $a -> $b"
  connect_bd_intf_net [get_bd_intf_pins $a] [get_bd_intf_pins $b]
}

proc must_connect_net {a b} {
  puts "CONNECT_NET $a -> $b"
  connect_bd_net [get_bd_pins $a] [get_bd_pins $b]
}

set ps [create_bd_cell -type ip -vlnv xilinx.com:ip:zynq_ultra_ps_e:3.5 zynq_ultra_ps_e_0]
set_property -dict [list \
  CONFIG.PSU__USE__DDR_INTF_REQUESTED {1} \
  CONFIG.PSU__USE__M_AXI_GP0 {1} \
  CONFIG.PSU__USE__M_AXI_GP2 {0} \
  CONFIG.PSU__USE__S_AXI_GP0 {1} \
  CONFIG.PSU__CRL_APB__PL0_REF_CTRL__FREQMHZ {150} \
] $ps

set rst [create_bd_cell -type ip -vlnv xilinx.com:ip:proc_sys_reset:5.0 proc_sys_reset_0]
set tpg [create_bd_cell -type ip -vlnv xilinx.com:ip:v_tpg:8.2 v_tpg_0]
set src_slice [create_bd_cell -type ip -vlnv xilinx.com:ip:axis_register_slice:1.1 axis_register_slice_src]
set src_fifo [create_bd_cell -type ip -vlnv xilinx.com:ip:axis_data_fifo:2.0 axis_data_fifo_src]
set vpss [create_bd_cell -type ip -vlnv xilinx.com:ip:v_proc_ss:2.3 v_proc_ss_0]
set out_fifo [create_bd_cell -type ip -vlnv xilinx.com:ip:axis_data_fifo:2.0 axis_data_fifo_out]
set vdma [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_vdma:6.3 axi_vdma_0]

# RGB888: 3 components, 8 bits/component, 1 sample/clock.
set_property -dict [list \
  CONFIG.MAX_DATA_WIDTH {8} \
  CONFIG.NUM_VIDEO_COMPONENTS {3} \
  CONFIG.SAMPLES_PER_CLOCK {1} \
] $tpg

foreach fifo [list $src_fifo $out_fifo] {
  set_property -dict [list \
    CONFIG.TDATA_NUM_BYTES {3} \
    CONFIG.HAS_TKEEP {1} \
    CONFIG.HAS_TLAST {1} \
    CONFIG.TUSER_WIDTH {1} \
    CONFIG.FIFO_DEPTH {512} \
  ] $fifo
}

# VPSS is configured for an RGB888 stream-compatible skeleton. Runtime registers
# still need to be programmed from PYNQ for 1920x1080 input and 640x640 RGB output.
set_property -dict [list \
  CONFIG.C_MAX_DATA_WIDTH {8} \
  CONFIG.C_NUM_VIDEO_COMPONENTS {3} \
  CONFIG.C_SAMPLES_PER_CLK {1} \
  CONFIG.C_ENABLE_DMA {false} \
  CONFIG.C_ENABLE_CSC {false} \
  CONFIG.C_MAX_COLS {1920} \
  CONFIG.C_MAX_ROWS {1080} \
] $vpss

# S2MM-only VDMA writes the 640x640 RGB stream to PS DDR through HPC0.
set_property -dict [list \
  CONFIG.c_include_mm2s {0} \
  CONFIG.c_include_s2mm {1} \
  CONFIG.c_include_sg {0} \
  CONFIG.c_m_axi_s2mm_data_width {128} \
  CONFIG.c_num_fstores {3} \
  CONFIG.c_use_s2mm_fsync {2} \
  CONFIG.c_s2mm_linebuffer_depth {512} \
] $vdma

must_connect_net zynq_ultra_ps_e_0/pl_clk0 proc_sys_reset_0/slowest_sync_clk
must_connect_net zynq_ultra_ps_e_0/pl_resetn0 proc_sys_reset_0/ext_reset_in

foreach p [get_bd_pins -hier -filter {TYPE == clk && DIR == I}] {
  if {[llength [get_bd_nets -quiet -of_objects $p]] == 0} {
    catch {connect_bd_net [get_bd_pins zynq_ultra_ps_e_0/pl_clk0] $p}
  }
}

foreach p [get_bd_pins -hier -filter {TYPE == rst && DIR == I}] {
  if {[llength [get_bd_nets -quiet -of_objects $p]] == 0} {
    set pname [get_property NAME $p]
    if {[string match -nocase "*aresetn*" $pname] || [string match -nocase "*rst_n*" $pname] || [string match -nocase "*resetn*" $pname] || [string match -nocase "*ap_rst_n*" $pname] || [string match -nocase "*axi_resetn*" $pname]} {
      catch {connect_bd_net [get_bd_pins proc_sys_reset_0/peripheral_aresetn] $p}
    } else {
      catch {connect_bd_net [get_bd_pins proc_sys_reset_0/peripheral_reset] $p}
    }
  }
}

must_connect_intf v_tpg_0/m_axis_video axis_register_slice_src/S_AXIS
must_connect_intf axis_register_slice_src/M_AXIS axis_data_fifo_src/S_AXIS
must_connect_intf axis_data_fifo_src/M_AXIS v_proc_ss_0/s_axis
must_connect_intf v_proc_ss_0/m_axis axis_data_fifo_out/S_AXIS
must_connect_intf axis_data_fifo_out/M_AXIS axi_vdma_0/S_AXIS_S2MM

set ctrl_sc [create_bd_cell -type ip -vlnv xilinx.com:ip:smartconnect:1.0 smartconnect_ctrl]
set_property -dict [list CONFIG.NUM_MI {3} CONFIG.NUM_SI {1}] $ctrl_sc
must_connect_net zynq_ultra_ps_e_0/pl_clk0 smartconnect_ctrl/aclk
must_connect_net proc_sys_reset_0/peripheral_aresetn smartconnect_ctrl/aresetn
must_connect_intf zynq_ultra_ps_e_0/M_AXI_HPM0_FPD smartconnect_ctrl/S00_AXI
must_connect_intf smartconnect_ctrl/M00_AXI v_tpg_0/s_axi_CTRL
must_connect_intf smartconnect_ctrl/M01_AXI v_proc_ss_0/s_axi_ctrl
must_connect_intf smartconnect_ctrl/M02_AXI axi_vdma_0/S_AXI_LITE

set mem_sc [create_bd_cell -type ip -vlnv xilinx.com:ip:smartconnect:1.0 smartconnect_mem]
set_property -dict [list CONFIG.NUM_SI {2} CONFIG.NUM_MI {1}] $mem_sc
must_connect_net zynq_ultra_ps_e_0/pl_clk0 smartconnect_mem/aclk
must_connect_net proc_sys_reset_0/peripheral_aresetn smartconnect_mem/aresetn
must_connect_intf axi_vdma_0/M_AXI_S2MM smartconnect_mem/S00_AXI
must_connect_intf v_proc_ss_0/m_axi_mm smartconnect_mem/S01_AXI
must_connect_intf smartconnect_mem/M00_AXI zynq_ultra_ps_e_0/S_AXI_HPC0_FPD

assign_bd_address
validate_bd_design
save_bd_design

set report_dir [file normalize [file join $root_dir "reports"]]
file mkdir $report_dir
report_ip_status -file [file join $report_dir "phase1_ip_status.rpt"]
write_bd_tcl -force [file join $root_dir "vivado" "phase1_ip_bd_recreate.tcl"]

puts "PHASE1_IP_BD_VALIDATE_PASS"

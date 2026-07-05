set script_dir [file dirname [info script]]
set root_dir [file normalize [file join $script_dir ".."]]
set project_path [file normalize [file join $root_dir "vivado" "phase1_ip_bd" "phase1_ip_bd.xpr"]]
set bd_path [file normalize [file join $root_dir "vivado" "phase1_ip_bd" "phase1_ip_bd.srcs" "sources_1" "bd" "phase1_ip_bd" "phase1_ip_bd.bd"]]
set report_dir [file normalize [file join $root_dir "reports"]]
file mkdir $report_dir
set report_path [file join $report_dir "phase1_bd_layout_report.txt"]

if {![file exists $project_path]} {
  error "Project not found: $project_path"
}
if {![file exists $bd_path]} {
  error "Block design not found: $bd_path"
}

open_project $project_path
open_bd_design $bd_path

set fp [open $report_path w]
puts $fp "PHASE1_BD_LAYOUT_START"
puts $fp "project=$project_path"
puts $fp "bd=$bd_path"
puts $fp ""
puts $fp "Visual grouping guide:"
puts $fp "1. Video data path: v_tpg_0 -> axis_register_slice_src -> axis_data_fifo_src -> v_proc_ss_0 -> axis_data_fifo_out -> axi_vdma_0"
puts $fp "2. AXI-Lite control path: zynq_ultra_ps_e_0/M_AXI_HPM0_FPD -> smartconnect_ctrl -> TPG/VPSS/VDMA control ports"
puts $fp "3. DDR write path: axi_vdma_0/M_AXI_S2MM and v_proc_ss_0/m_axi_mm -> smartconnect_mem -> zynq_ultra_ps_e_0/S_AXI_HPC0_FPD"
puts $fp "4. Clock/reset: zynq_ultra_ps_e_0/pl_clk0 and proc_sys_reset_0 fan out to all PL IP"
puts $fp ""
puts $fp "Cells:"
foreach cell [lsort [get_bd_cells -quiet]] {
  puts $fp "  $cell"
}

puts "PHASE1_BD_LAYOUT_INFO running Vivado regenerate_bd_layout"
if {[catch {regenerate_bd_layout -routing} layout_error]} {
  puts $fp "regenerate_bd_layout -routing failed: $layout_error"
  puts $fp "retrying regenerate_bd_layout without -routing"
  regenerate_bd_layout
} else {
  puts $fp "regenerate_bd_layout -routing completed"
}

validate_bd_design
save_bd_design

puts $fp ""
puts $fp "PHASE1_BD_LAYOUT_PASS"
close $fp

puts "PHASE1_BD_LAYOUT_PASS"
close_project

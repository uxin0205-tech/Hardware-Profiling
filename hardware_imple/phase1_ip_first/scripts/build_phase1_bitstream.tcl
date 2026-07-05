# Build the user-edited Vivado project from a no-space temporary path.
# Reason: Vivado 2025.1 HLS-based video IP fails when project/run paths contain spaces.
set script_dir [file dirname [info script]]
set root_dir [file normalize [file join $script_dir ".."]]
set src_project_dir [file join $root_dir "vivado" "phase1_ip_bd"]
set src_xpr [file join $src_project_dir "phase1_ip_bd.xpr"]
set build_root "C:/tmp/phase1_ip_bd_build_current"
set export_dir [file join $root_dir "export"]
set jupyter_export_dir [file join $export_dir "jupyter_uxin_chen"]
set user_board_repo "C:/Users/uxin0/AppData/Roaming/Xilinx/Vivado/2025.1/xhub/board_store/xilinx_board_store/XilinxBoardStore/Vivado/2025.1/boards"

if {![file exists $src_xpr]} { error "Cannot find source project: $src_xpr" }
if {[file isdirectory $user_board_repo]} {
  set_param board.repoPaths [list $user_board_repo]
}

file mkdir "C:/tmp"
if {[file exists $build_root]} {
  set archive_root "${build_root}_old_[clock format [clock seconds] -format %Y%m%d_%H%M%S]"
  file rename -force $build_root $archive_root
}
file mkdir $build_root
foreach item [glob -nocomplain [file join $src_project_dir *]] {
  file copy -force $item $build_root
}

set xpr [file join $build_root "phase1_ip_bd.xpr"]
file mkdir $export_dir
file mkdir $jupyter_export_dir

open_project $xpr
set bd_file [get_files -quiet */phase1_ip_bd.bd]
if {[llength $bd_file] == 0} { error "Cannot find phase1_ip_bd.bd" }
open_bd_design [lindex $bd_file 0]
validate_bd_design
save_bd_design

make_wrapper -files $bd_file -top -force
set wrapper_files [glob -nocomplain [file join $build_root "phase1_ip_bd.gen" "sources_1" "bd" "phase1_ip_bd" "hdl" "*_wrapper.v"]]
if {[llength $wrapper_files] == 0} { error "Cannot find generated wrapper" }
add_files -norecurse $wrapper_files
update_compile_order -fileset sources_1

foreach r [get_runs -quiet *synth*] { catch {reset_run $r} }
catch {reset_run impl_1}

launch_runs synth_1 -jobs 8
wait_on_run synth_1
if {[get_property PROGRESS [get_runs synth_1]] ne "100%"} { error "synth_1 did not complete" }

launch_runs impl_1 -to_step write_bitstream -jobs 8
wait_on_run impl_1
if {[get_property PROGRESS [get_runs impl_1]] ne "100%"} { error "impl_1/write_bitstream did not complete" }

set bit_files [glob -nocomplain [file join $build_root "phase1_ip_bd.runs" "impl_1" "*.bit"]]
set hwh_files [glob -nocomplain [file join $build_root "phase1_ip_bd.gen" "sources_1" "bd" "phase1_ip_bd" "hw_handoff" "*.hwh"]]
if {[llength $bit_files] == 0} { error "No bitstream found" }
if {[llength $hwh_files] == 0} { error "No HWH found" }

set bit_out [file join $export_dir "phase1_ip_bd.bit"]
set hwh_out [file join $export_dir "phase1_ip_bd.hwh"]
set xsa_out [file join $export_dir "phase1_ip_bd.xsa"]
file copy -force [lindex $bit_files 0] $bit_out
file copy -force [lindex $hwh_files 0] $hwh_out
write_hw_platform -fixed -include_bit -force -file $xsa_out
file copy -force $bit_out [file join $jupyter_export_dir "phase1_ip_bd.bit"]
file copy -force $hwh_out [file join $jupyter_export_dir "phase1_ip_bd.hwh"]
file copy -force $xsa_out [file join $jupyter_export_dir "phase1_ip_bd.xsa"]

puts "PHASE1_BITSTREAM_EXPORT_DONE export_dir=$export_dir jupyter_export_dir=$jupyter_export_dir build_root=$build_root"
close_project

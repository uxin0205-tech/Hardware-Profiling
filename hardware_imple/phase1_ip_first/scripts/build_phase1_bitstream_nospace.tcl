set script_dir [file dirname [info script]]
set formal_root [file normalize [file join $script_dir ".."]]
set build_root "C:/tmp/phase1_ip_build"
set export_dir [file join $formal_root "export"]
file mkdir $build_root
file mkdir $export_dir

set phase1_root_dir $build_root
set phase1_project_dir "./vivado/phase1_ip_bd"
source [file join $script_dir "create_phase1_ip_bd.tcl"]

set xpr [file join $build_root "vivado" "phase1_ip_bd" "phase1_ip_bd.xpr"]
set bd_file [get_files -quiet */phase1_ip_bd.bd]
if {[llength $bd_file] == 0} {
  error "Cannot find phase1_ip_bd.bd"
}

make_wrapper -files $bd_file -top -force
set wrapper_files [glob -nocomplain [file join $build_root "vivado" "phase1_ip_bd" "phase1_ip_bd.gen" "sources_1" "bd" "phase1_ip_bd" "hdl" "*_wrapper.v"]]
if {[llength $wrapper_files] == 0} {
  error "Cannot find generated wrapper"
}
add_files -norecurse $wrapper_files
update_compile_order -fileset sources_1

launch_runs synth_1 -jobs 8
wait_on_run synth_1
if {[get_property PROGRESS [get_runs synth_1]] ne "100%"} {
  error "synth_1 did not complete"
}

launch_runs impl_1 -to_step write_bitstream -jobs 8
wait_on_run impl_1
if {[get_property PROGRESS [get_runs impl_1]] ne "100%"} {
  error "impl_1/write_bitstream did not complete"
}

set bit_files [glob -nocomplain [file join $build_root "vivado" "phase1_ip_bd" "phase1_ip_bd.runs" "impl_1" "*.bit"]]
set hwh_files [glob -nocomplain [file join $build_root "vivado" "phase1_ip_bd" "phase1_ip_bd.gen" "sources_1" "bd" "phase1_ip_bd" "hw_handoff" "*.hwh"]]
if {[llength $bit_files] == 0} { error "No bitstream found" }
if {[llength $hwh_files] == 0} { error "No HWH found" }
file copy -force [lindex $bit_files 0] [file join $export_dir "phase1_ip_bd.bit"]
file copy -force [lindex $hwh_files 0] [file join $export_dir "phase1_ip_bd.hwh"]
write_hw_platform -fixed -include_bit -force -file [file join $export_dir "phase1_ip_bd.xsa"]

puts "PHASE1_BITSTREAM_EXPORT_DONE export_dir=$export_dir build_root=$build_root"

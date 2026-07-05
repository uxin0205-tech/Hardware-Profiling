open_project axi_stream_grayscale_prj
set_top axi_stream_grayscale
add_files grayscale.cpp
add_files grayscale.hpp
add_files -tb tb_grayscale.cpp
open_solution "solution1" -flow_target vivado
set_part {xczu7ev-ffvc1156-2-e}
create_clock -period 6.667 -name default
csim_design
csynth_design
export_design -format ip_catalog
exit

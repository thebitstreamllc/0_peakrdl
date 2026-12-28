#*****************************************************************************************
# create_project.tcl
#
# Recreate the PeakRDL PYNQ-Z1 Vivado 2025.2 project from in-tree sources.
# RTL, constraints, and this script stay in the repository; the generated
# project is written under hw/build/ (gitignored).
#
# Paths are resolved from this script's directory, so the script can be
# sourced from the repository root, hw/scripts/, or any other working directory.
#
# CLI (from the repository root):
#   vivado -mode batch -source hw/scripts/create_project.tcl
#   vivado -mode batch -source hw/scripts/create_project.tcl -tclargs --project_name peakrdl_pynq_z1
#   vivado -mode batch -source hw/scripts/create_project.tcl -tclargs --board_repo /path/to/board_files
#
# Vivado GUI Tcl Console:
#   source <repo>/hw/scripts/create_project.tcl
#
# Optional -tclargs:
#   --project_name <name>   Project / .xpr name (default: peakrdl_pynq_z1)
#   --build_dir <path>      Parent directory for the project (default: <repo>/hw/build)
#   --board_repo <path>     Digilent board-file repository (sets board_part_repo_paths)
#   --help                  Print this help and return
#*****************************************************************************************

# ------------------------------------------------------------------------------
# Path helpers
# ------------------------------------------------------------------------------
proc peakrdl_script_dir {} {
  set script_path [file normalize [info script]]
  if { $script_path eq "" } {
    error "Unable to resolve the path of create_project.tcl (info script is empty)."
  }
  return [file dirname $script_path]
}

proc peakrdl_require_file { path description } {
  if { ![file isfile $path] } {
    error "Required $description not found: $path"
  }
}

proc peakrdl_print_help {} {
  puts "Usage:"
  puts "  vivado -mode batch -source hw/scripts/create_project.tcl ?-tclargs <options>?"
  puts "  source <path-to>/hw/scripts/create_project.tcl"
  puts ""
  puts "Options (pass after -tclargs on the Vivado command line):"
  puts "  --project_name <name>   Vivado project name (default: peakrdl_pynq_z1)"
  puts "  --build_dir <path>      Directory that will contain <project_name>/ (default: <repo>/hw/build)"
  puts "  --board_repo <path>     Optional Digilent board-file repository"
  puts "  --help                  Show this help"
}

# ------------------------------------------------------------------------------
# Defaults and argument parsing
# ------------------------------------------------------------------------------
set script_dir [peakrdl_script_dir]
set hw_dir     [file normalize [file join $script_dir ..]]
set rtl_dir    [file join $hw_dir rtl CSR]
set constr_dir [file join $hw_dir constraints]

set project_name "peakrdl_pynq_z1"
set build_dir    [file join $hw_dir build]
set board_repo   ""
set part_name    "xc7z020clg400-1"
set board_part   "www.digilentinc.com:pynq-z1:part0:1.0"

# Vivado batch mode exposes -tclargs through $::argc / $::argv.
# When the script is sourced from the GUI Tcl Console, argc is typically 0.
if { [info exists ::argc] && $::argc > 0 } {
  for { set i 0 } { $i < $::argc } { incr i } {
    set option [string trim [lindex $::argv $i]]
    switch -exact -- $option {
      "--project_name" {
        incr i
        if { $i >= $::argc } {
          error "Missing value for --project_name"
        }
        set project_name [lindex $::argv $i]
      }
      "--build_dir" {
        incr i
        if { $i >= $::argc } {
          error "Missing value for --build_dir"
        }
        set build_dir [file normalize [lindex $::argv $i]]
      }
      "--board_repo" {
        incr i
        if { $i >= $::argc } {
          error "Missing value for --board_repo"
        }
        set board_repo [file normalize [lindex $::argv $i]]
      }
      "--help" -
      "-help" -
      "-h" {
        peakrdl_print_help
        return
      }
      default {
        if { [regexp {^-} $option] } {
          error "Unknown option '$option'. Pass --help for usage."
        }
      }
    }
  }
}

set build_dir   [file normalize $build_dir]
set project_dir [file join $build_dir $project_name]

# ------------------------------------------------------------------------------
# In-tree sources (referenced in place; never imported/copied into .srcs)
# ------------------------------------------------------------------------------
set rtl_pkg   [file join $rtl_dir csr_pkg.sv]
set rtl_csr   [file join $rtl_dir csr.sv]
set rtl_wrap  [file join $rtl_dir csr_wrap.sv]
set rtl_top   [file join $rtl_dir csr_top.v]
set xdc_pins  [file join $constr_dir pins.xdc]
set main_bd_tcl [file join $script_dir main_bd.tcl]

peakrdl_require_file $rtl_pkg    "RTL source"
peakrdl_require_file $rtl_csr    "RTL source"
peakrdl_require_file $rtl_wrap   "RTL source"
peakrdl_require_file $rtl_top    "RTL source"
peakrdl_require_file $xdc_pins   "constraint file"
peakrdl_require_file $main_bd_tcl "block-design script"

if { $board_repo ne "" && ![file isdirectory $board_repo] } {
  error "Board repository directory not found: $board_repo"
}

puts "INFO: Script directory : $script_dir"
puts "INFO: Project name     : $project_name"
puts "INFO: Project directory: $project_dir"
puts "INFO: Target part      : $part_name"

# ------------------------------------------------------------------------------
# Create the project under hw/build/<project_name>
# ------------------------------------------------------------------------------
if { [current_project -quiet] ne "" } {
  close_project
}

file mkdir $build_dir

# -force recreates the project if a previous run left one in this directory.
create_project -force $project_name $project_dir -part $part_name

set proj [current_project]
set_property target_language    Verilog $proj
set_property simulator_language Mixed   $proj
set_property default_lib        xil_defaultlib $proj

# Board files are optional. main_bd.tcl sets every PS7 CONFIG.PCW_* property,
# so the design can be built from -part alone when the PYNQ-Z1 board is absent.
if { $board_repo ne "" } {
  set_property board_part_repo_paths $board_repo $proj
  puts "INFO: board_part_repo_paths = $board_repo"
}

set board_matches [get_board_parts -quiet $board_part]
if { [llength $board_matches] > 0 } {
  set_property board_part $board_part $proj
  puts "INFO: Using board_part $board_part"
} else {
  puts "WARNING: Board part '$board_part' was not found."
  puts "WARNING: Continuing with -part $part_name only."
  puts "WARNING: Install Digilent board files or re-run with --board_repo <path> to enable the board preset."
}

# ------------------------------------------------------------------------------
# Add RTL and constraints in place
# ------------------------------------------------------------------------------
# Compile order: package, generated CSR, wrapper, Verilog top.
set rtl_files [list $rtl_pkg $rtl_csr $rtl_wrap $rtl_top]
add_files -norecurse -fileset sources_1 $rtl_files

foreach sv_file [list $rtl_pkg $rtl_csr $rtl_wrap] {
  set_property file_type SystemVerilog [get_files -of_objects [get_filesets sources_1] $sv_file]
}

add_files -norecurse -fileset constrs_1 $xdc_pins
set_property file_type XDC [get_files -of_objects [get_filesets constrs_1] $xdc_pins]

# Resolve csr_top before the block design instantiates it as a module reference.
update_compile_order -fileset sources_1

if { [can_resolve_reference csr_top] == 0 } {
  error "Vivado could not resolve module reference 'csr_top'. Check that the RTL files were added and compiled."
}

# ------------------------------------------------------------------------------
# Build, validate, and save main_bd.bd
# ------------------------------------------------------------------------------
puts "INFO: Sourcing $main_bd_tcl"
source $main_bd_tcl

set bd_file [get_files -quiet main_bd.bd]
if { $bd_file eq "" } {
  error "main_bd.bd was not created. See the log from main_bd.tcl."
}

# ------------------------------------------------------------------------------
# HDL wrapper and top module
# ------------------------------------------------------------------------------
set wrapper_path [make_wrapper -files [get_files main_bd.bd] -top]
add_files -norecurse -fileset sources_1 $wrapper_path

set_property top main_bd_wrapper [get_filesets sources_1]
set_property top_auto_set 0 [get_filesets sources_1]
update_compile_order -fileset sources_1

puts "INFO: Project created: [file join $project_dir ${project_name}.xpr]"
puts "INFO: Top module     : [get_property top [get_filesets sources_1]]"
puts "INFO: Sources are referenced in place from hw/rtl and hw/constraints."

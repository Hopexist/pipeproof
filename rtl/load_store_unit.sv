module load_store_unit
  import rv32_pkg::*;
(
    input  logic        is_load,
    input  logic        is_store,
    input  mem_op_e     op,
    input  logic [31:0] addr,
    input  logic [31:0] store_data,
    output logic [31:0] mem_addr,    // word aligned; masks select byte lanes
    output logic [3:0]  mem_rmask,
    output logic [3:0]  mem_wmask,
    output logic [31:0] mem_wdata,
    input  logic [31:0] mem_rdata,
    output logic [31:0] load_data,
    output logic        misaligned
);
  /* verilator lint_off UNUSED */
  // Stub: replaced once the test has been seen failing.
  assign mem_addr = '0;
  assign mem_rmask = '0;
  assign mem_wmask = '0;
  assign mem_wdata = '0;
  assign load_data = '0;
  assign misaligned = '0;
endmodule

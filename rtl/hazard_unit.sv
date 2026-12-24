module hazard_unit
  import rv32_pkg::*;
(
    input  logic       id_valid,
    input  logic [4:0] id_rs1,
    input  logic [4:0] id_rs2,
    input  logic       ex_valid,
    input  logic [4:0] ex_rs1,
    input  logic [4:0] ex_rs2,
    input  logic [4:0] ex_rd,
    input  logic       ex_is_load,
    input  logic       ex_redirect,
    input  logic       mem_valid,
    input  logic [4:0] mem_rd,
    input  logic       mem_trap,
    input  logic       wb_valid,
    input  logic [4:0] wb_rd,
    output fwd_sel_e   ex_fwd_rs1,
    output fwd_sel_e   ex_fwd_rs2,
    output logic       stall_if_id,  // hold the PC and IF/ID
    output logic       flush_id,     // these three empty the slot entering the stage
    output logic       flush_ex,
    output logic       flush_mem
);
  /* verilator lint_off UNUSED */
  // Stub: replaced once the test has been seen failing.
  assign ex_fwd_rs1 = fwd_sel_e'(0);
  assign ex_fwd_rs2 = fwd_sel_e'(0);
  assign stall_if_id = '0;
  assign flush_id = '0;
  assign flush_ex = '0;
  assign flush_mem = '0;
endmodule

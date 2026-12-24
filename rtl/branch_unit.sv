module branch_unit
  import rv32_pkg::*;
(
    input  logic        is_branch,
    input  logic        is_jal,
    input  logic        is_jalr,
    input  branch_op_e  op,
    input  logic [31:0] rs1,
    input  logic [31:0] rs2,
    input  logic [31:0] pc,
    input  logic [31:0] imm,
    output logic        redirect,
    output logic [31:0] target,
    output logic        misaligned
);
  /* verilator lint_off UNUSED */
  // Stub: replaced once the test has been seen failing.
  assign redirect = '0;
  assign target = '0;
  assign misaligned = '0;
endmodule

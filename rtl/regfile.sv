module regfile
  import rv32_pkg::*;
(
    input  logic        clk,
    input  logic        rst_n,
    input  logic [4:0]  rs1_addr,
    input  logic [4:0]  rs2_addr,
    output logic [31:0] rs1_rdata,
    output logic [31:0] rs2_rdata,
    input  logic        rd_wen,
    input  logic [4:0]  rd_addr,
    input  logic [31:0] rd_wdata
);
  /* verilator lint_off UNUSED */
  // Stub: replaced once the test has been seen failing.
  assign rs1_rdata = '0;
  assign rs2_rdata = '0;
endmodule

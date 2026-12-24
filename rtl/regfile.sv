module regfile (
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
  logic [31:0] regs [32];
  logic        write;

  assign write = rd_wen && rd_addr != '0;

  // x0 is never written, so it keeps its reset value of 0.
  always_ff @(posedge clk) begin
    if (!rst_n)     regs <= '{default: '0};
    else if (write) regs[rd_addr] <= rd_wdata;
  end

  // A read in the write cycle returns the new value.
  assign rs1_rdata = write && rd_addr == rs1_addr ? rd_wdata : regs[rs1_addr];
  assign rs2_rdata = write && rd_addr == rs2_addr ? rd_wdata : regs[rs2_addr];
endmodule

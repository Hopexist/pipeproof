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
  logic [3:0]  lanes;
  logic        unaligned;
  logic [31:0] shifted;

  always_comb begin
    unique case (op)
      MEM_B, MEM_BU: {lanes, unaligned} = {4'b0001, 1'b0};
      MEM_H, MEM_HU: {lanes, unaligned} = {4'b0011, addr[0]};
      MEM_W:         {lanes, unaligned} = {4'b1111, addr[1:0] != 2'b00};
      default:       {lanes, unaligned} = '0;
    endcase
  end

  assign misaligned = (is_load || is_store) && unaligned;
  assign mem_addr   = {addr[31:2], 2'b00};
  assign mem_rmask  = is_load && !unaligned ? lanes << addr[1:0] : '0;
  assign mem_wmask  = is_store && !unaligned ? lanes << addr[1:0] : '0;
  assign mem_wdata  = store_data << {addr[1:0], 3'b000};
  assign shifted    = mem_rdata >> {addr[1:0], 3'b000};

  always_comb begin
    unique case (op)
      MEM_B:   load_data = {{24{shifted[7]}}, shifted[7:0]};
      MEM_H:   load_data = {{16{shifted[15]}}, shifted[15:0]};
      MEM_W:   load_data = shifted;
      MEM_BU:  load_data = {24'b0, shifted[7:0]};
      MEM_HU:  load_data = {16'b0, shifted[15:0]};
      default: load_data = '0;
    endcase
  end
endmodule

// Five-stage pipeline: IF, ID, EX, MEM, WB. Branches resolve in EX and are predicted not taken.
// Traps travel with their instruction and take effect in MEM, where the last cause is known.
module core
  import rv32_pkg::*;
(
    input  logic        clk,
    input  logic        rst_n,

    // Both memories answer in the same cycle. The word at imem_addr must be on imem_rdata.
    output logic [31:0] imem_addr,
    input  logic [31:0] imem_rdata,
    output logic [31:0] dmem_addr,       // word aligned; the masks select byte lanes
    output logic [3:0]  dmem_rmask,
    output logic [3:0]  dmem_wmask,
    output logic [31:0] dmem_wdata,
    input  logic [31:0] dmem_rdata,

    // One record per finished instruction, with RVFI meanings. Unused fields and lanes are 0.
    output logic        retire_valid,
    output logic [63:0] retire_order,
    output logic [31:0] retire_insn,
    output logic [31:0] retire_pc,
    output logic [31:0] retire_next_pc,
    output logic [4:0]  retire_rd_addr,
    output logic [31:0] retire_rd_wdata,
    output logic [31:0] retire_mem_addr,
    output logic [3:0]  retire_mem_rmask,
    output logic [3:0]  retire_mem_wmask,
    output logic [31:0] retire_mem_rdata,
    output logic [31:0] retire_mem_wdata,
    output logic        retire_trap
);
  logic stall_if_id, flush_id, flush_ex, flush_mem;
  logic halted;

  // ---- IF ----
  logic [31:0] if_pc;
  logic        ex_redirect;
  logic [31:0] ex_target;

  assign imem_addr = if_pc;

  always_ff @(posedge clk) begin
    if (!rst_n)                       if_pc <= '0;
    else if (ex_redirect)             if_pc <= ex_target;
    else if (!stall_if_id && !halted) if_pc <= if_pc + 32'd4;
  end

  // ---- ID ----
  logic        id_valid;
  logic [31:0] id_pc, id_insn;

  always_ff @(posedge clk) begin
    if (!rst_n || flush_id) begin
      id_valid <= 1'b0;
    end else if (!stall_if_id) begin
      id_valid <= !halted;
      id_pc    <= if_pc;
      id_insn  <= imem_rdata;
    end
  end

  logic [4:0]  id_rd, id_rs1, id_rs2;
  imm_type_e   id_imm_type;
  alu_op_e     id_alu_op;
  alu_a_sel_e  id_alu_a_sel;
  logic        id_alu_b_imm, id_is_load, id_is_store, id_is_branch, id_is_jal, id_is_jalr;
  logic        id_is_env, id_illegal;
  logic [31:0] id_imm, id_rs1_data, id_rs2_data;

  decoder decoder_i (
      .insn     (id_insn),
      .rd_addr  (id_rd),
      .rs1_addr (id_rs1),
      .rs2_addr (id_rs2),
      .imm_type (id_imm_type),
      .alu_op   (id_alu_op),
      .alu_a_sel(id_alu_a_sel),
      .alu_b_imm(id_alu_b_imm),
      .is_load  (id_is_load),
      .is_store (id_is_store),
      .is_branch(id_is_branch),
      .is_jal   (id_is_jal),
      .is_jalr  (id_is_jalr),
      .is_env   (id_is_env),
      .illegal  (id_illegal)
  );

  imm_gen imm_gen_i (
      .insn    (id_insn[31:7]),
      .imm_type(id_imm_type),
      .imm     (id_imm)
  );

  logic        wb_valid;
  logic [4:0]  wb_rd;
  logic [31:0] wb_wdata;

  regfile regfile_i (
      .clk,
      .rst_n,
      .rs1_addr (id_rs1),
      .rs2_addr (id_rs2),
      .rs1_rdata(id_rs1_data),
      .rs2_rdata(id_rs2_data),
      .rd_wen   (wb_valid),
      .rd_addr  (wb_rd),
      .rd_wdata (wb_wdata)
  );

  // ---- EX ----
  logic        ex_valid;
  logic [31:0] ex_pc, ex_insn, ex_imm, ex_rs1_data, ex_rs2_data;
  logic [4:0]  ex_rd, ex_rs1, ex_rs2;
  alu_op_e     ex_alu_op;
  alu_a_sel_e  ex_alu_a_sel;
  logic        ex_alu_b_imm, ex_is_load, ex_is_store, ex_is_branch, ex_is_jal, ex_is_jalr, ex_trap;

  always_ff @(posedge clk) begin
    ex_valid     <= rst_n && !flush_ex && id_valid;
    ex_pc        <= id_pc;
    ex_insn      <= id_insn;
    ex_imm       <= id_imm;
    ex_rs1_data  <= id_rs1_data;
    ex_rs2_data  <= id_rs2_data;
    ex_rd        <= id_rd;
    ex_rs1       <= id_rs1;
    ex_rs2       <= id_rs2;
    ex_alu_op    <= id_alu_op;
    ex_alu_a_sel <= id_alu_a_sel;
    ex_alu_b_imm <= id_alu_b_imm;
    ex_is_load   <= id_is_load;
    ex_is_store  <= id_is_store;
    ex_is_branch <= id_is_branch;
    ex_is_jal    <= id_is_jal;
    ex_is_jalr   <= id_is_jalr;
    ex_trap      <= id_is_env || id_illegal;
  end

  fwd_sel_e    ex_fwd_rs1, ex_fwd_rs2;
  logic [31:0] ex_rs1_value, ex_rs2_value, ex_alu_a, ex_alu_b, ex_alu_result;
  logic [31:0] ex_pc_plus_4, ex_result, ex_next_pc;
  logic        ex_taken, ex_misaligned;
  logic [31:0] mem_result;

  always_comb begin
    unique case (ex_fwd_rs1)
      FWD_MEM: ex_rs1_value = mem_result;
      FWD_WB:  ex_rs1_value = wb_wdata;
      default: ex_rs1_value = ex_rs1_data;
    endcase
    unique case (ex_fwd_rs2)
      FWD_MEM: ex_rs2_value = mem_result;
      FWD_WB:  ex_rs2_value = wb_wdata;
      default: ex_rs2_value = ex_rs2_data;
    endcase
    unique case (ex_alu_a_sel)
      A_PC:    ex_alu_a = ex_pc;
      A_ZERO:  ex_alu_a = '0;
      default: ex_alu_a = ex_rs1_value;
    endcase
    ex_alu_b = ex_alu_b_imm ? ex_imm : ex_rs2_value;
  end

  alu alu_i (
      .op    (ex_alu_op),
      .a     (ex_alu_a),
      .b     (ex_alu_b),
      .result(ex_alu_result)
  );

  branch_unit branch_unit_i (
      .is_branch (ex_is_branch),
      .is_jal    (ex_is_jal),
      .is_jalr   (ex_is_jalr),
      .op        (branch_op_e'(ex_insn[14:12])),
      .rs1       (ex_rs1_value),
      .rs2       (ex_rs2_value),
      .pc        (ex_pc),
      .imm       (ex_imm),
      .redirect  (ex_taken),
      .target    (ex_target),
      .misaligned(ex_misaligned)
  );

  assign ex_pc_plus_4 = ex_pc + 32'd4;
  assign ex_result    = ex_is_jal || ex_is_jalr ? ex_pc_plus_4 : ex_alu_result;
  assign ex_next_pc   = ex_taken ? ex_target : ex_pc_plus_4;
  // A jump to a misaligned target traps instead of redirecting.
  assign ex_redirect  = ex_valid && ex_taken && !ex_misaligned;

  // ---- MEM ----
  logic        mem_valid, mem_is_load, mem_is_store, mem_early_trap, mem_misaligned, mem_trap;
  logic [31:0] mem_pc, mem_insn, mem_next_pc, mem_store_data, mem_load_data, mem_lanes;
  logic [4:0]  mem_rd;

  always_ff @(posedge clk) begin
    mem_valid      <= rst_n && !flush_mem && ex_valid;
    mem_pc         <= ex_pc;
    mem_insn       <= ex_insn;
    mem_next_pc    <= ex_next_pc;
    mem_rd         <= ex_rd;
    mem_result     <= ex_result;
    mem_store_data <= ex_rs2_value;
    mem_is_load    <= ex_is_load;
    mem_is_store   <= ex_is_store;
    mem_early_trap <= ex_trap || ex_misaligned;
  end

  load_store_unit load_store_unit_i (
      .is_load   (mem_valid && mem_is_load),
      .is_store  (mem_valid && mem_is_store),
      .op        (mem_op_e'(mem_insn[14:12])),
      .addr      (mem_result),
      .store_data(mem_store_data),
      .mem_addr  (dmem_addr),
      .mem_rmask (dmem_rmask),
      .mem_wmask (dmem_wmask),
      .mem_wdata (dmem_wdata),
      .mem_rdata (dmem_rdata),
      .load_data (mem_load_data),
      .misaligned(mem_misaligned)
  );

  assign mem_trap = mem_early_trap || mem_misaligned;

  always_comb begin
    for (int i = 0; i < 4; i++) mem_lanes[8*i+:8] = {8{dmem_rmask[i] || dmem_wmask[i]}};
  end

  // The core stays halted until reset.
  always_ff @(posedge clk) begin
    if (!rst_n)                     halted <= 1'b0;
    else if (mem_valid && mem_trap) halted <= 1'b1;
  end

  // ---- WB ----
  logic        wb_trap;
  logic [31:0] wb_pc, wb_insn, wb_next_pc, wb_mem_addr, wb_mem_rdata, wb_mem_wdata;
  logic [3:0]  wb_mem_rmask, wb_mem_wmask;
  logic [63:0] wb_order;

  always_ff @(posedge clk) begin
    wb_valid     <= rst_n && mem_valid;
    wb_pc        <= mem_pc;
    wb_insn      <= mem_insn;
    wb_next_pc   <= mem_trap ? mem_pc : mem_next_pc;
    wb_rd        <= mem_trap ? '0 : mem_rd;
    wb_wdata     <= mem_is_load ? mem_load_data : mem_result;
    wb_mem_addr  <= mem_lanes == '0 ? '0 : dmem_addr;
    wb_mem_rmask <= dmem_rmask;
    wb_mem_wmask <= dmem_wmask;
    wb_mem_rdata <= dmem_rmask == '0 ? '0 : dmem_rdata & mem_lanes;
    wb_mem_wdata <= dmem_wmask == '0 ? '0 : dmem_wdata & mem_lanes;
    wb_trap      <= mem_trap;
  end

  always_ff @(posedge clk) begin
    if (!rst_n)        wb_order <= '0;
    else if (wb_valid) wb_order <= wb_order + 64'd1;
  end

  assign retire_valid     = wb_valid;
  assign retire_order     = wb_order;
  assign retire_insn      = wb_insn;
  assign retire_pc        = wb_pc;
  assign retire_next_pc   = wb_next_pc;
  assign retire_rd_addr   = wb_rd;
  assign retire_rd_wdata  = wb_rd == '0 ? '0 : wb_wdata;
  assign retire_mem_addr  = wb_mem_addr;
  assign retire_mem_rmask = wb_mem_rmask;
  assign retire_mem_wmask = wb_mem_wmask;
  assign retire_mem_rdata = wb_mem_rdata;
  assign retire_mem_wdata = wb_mem_wdata;
  assign retire_trap      = wb_trap;

  // ---- Hazards ----
  hazard_unit hazard_unit_i (
      .id_valid,
      .id_rs1,
      .id_rs2,
      .ex_valid,
      .ex_rs1,
      .ex_rs2,
      .ex_rd,
      .ex_is_load,
      .ex_redirect,
      .mem_valid,
      .mem_rd,
      .mem_trap,
      .wb_valid,
      .wb_rd,
      .ex_fwd_rs1,
      .ex_fwd_rs2,
      .stall_if_id,
      .flush_id,
      .flush_ex,
      .flush_mem
  );
endmodule

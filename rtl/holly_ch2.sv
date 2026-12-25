// holly_ch2.sv: the channel-2 DMA, as Flycast's DMAC_Ch2St (dmac.cpp) does it: started by Holly's SB_C2DST, it moves
// SB_C2DLEN bytes from main RAM at the SH-4's SAR2 to SB_C2DSTAT:
//   - 0x10000000-0x10FFFFE0 (and the mirror at 0x12...): the tile accelerator's FIFO, as a stream of 32-bit words
//     (below 0x10800000 the polygon path; above it the YUV converter, whose words are read and dropped: no game of the
//     ten sends any);
//   - 0x11000000-0x11FFFFE0 (and 0x13...): video memory over the texture path, 64 bits wide when SB_LMMODE0 (SB_LMMODE1
//     for 0x13...) is 0, else 32 bits wide (each longword at 32-bit offset o lands in bank o[22], at 64-bit word
//     o[21:2], Flycast's pvr_map32).
// As Flycast: the source must be area 3 (else done at once and nothing moved); DMAOR must read 0x8201 under 0xFFFF8201
// (else nothing happens at all, and SB_C2DST stays 1); the texture path leaves SB_C2DSTAT at the end of what it wrote,
// as a 0xA4/0xA5 address, the FIFO path leaves it as it was. The engine's done is Holly's (ISTNRM bit 19, SB_C2DST and
// SB_C2DLEN 0) and the DMAC's (TE, DMATCR2 0, SAR2 advanced by `moved`).
//
// Memory: main RAM and video memory in DDR3 (64-bit words; MAIN_BASE, VRAM_BASE, the video memory in the 64-bit path's
// layout). Reads go in bursts of up to 16 beats that do not cross a 128-byte line of the source (nor, for the texture
// path, of the destination) into a 32-beat FIFO. The FIFO path reads ahead while the stream drains; the texture path
// reads a chunk, then writes it as one burst (twice its beats on the 32-bit path, each beat one longword in its bank's
// half), then goes on.
`default_nettype none
module holly_ch2 #(
	parameter logic [25:0] MAIN_BASE = 26'h300_0000,
	parameter logic [25:0] VRAM_BASE = 26'h320_0000
) (
	input  logic        clk,
	input  logic        rst,

	input  logic        start,          // holly_sb c2d_start
	input  logic [31:0] sar2,           // the SH-4's DMAC channel 2 and DMAOR
	input  logic [31:0] dmaor,
	input  logic [31:0] c2dstat,        // holly_sb's SB_C2DSTAT, SB_C2DLEN, SB_LMMODE0/1
	input  logic [31:0] c2dlen,
	input  logic        lmmode0,
	input  logic        lmmode1,
	output logic        done,           // one clock
	output logic [31:0] stat_end,       // SB_C2DSTAT after the transfer (with done)
	output logic [31:0] moved,          // bytes (with done)
	output logic        busy,

	output logic        ta_valid,       // the tile accelerator's FIFO input
	input  logic        ta_ready,
	output logic [31:0] ta_data,

	output logic        m_rd,           // DDR3 (aw_ddrarb)
	output logic        m_we,
	output logic [25:0] m_addr,
	output logic [7:0]  m_burst,
	output logic [63:0] m_wdata,
	output logic [7:0]  m_be,
	input  logic        m_busy,
	input  logic        m_rvalid,
	input  logic [63:0] m_rdata
);
	typedef enum logic [2:0] { S_IDLE, S_FIFO, S_TRD, S_TWAIT, S_TWR, S_END } st_t;
	st_t st;
	typedef enum logic [1:0] { P_POLY, P_YUV, P_T64, P_T32 } path_t;
	path_t path;

	logic [20:0] src_w;                 // the next source beat to read (64-bit word of main RAM, 16 MB)
	logic [21:0] rd_left;               // beats still to read
	logic [20:0] dst_w;                 // texture path: the next beat's 64-bit word (T64) or longword index (T32)
	logic [31:0] len, stat0;

	// the FIFO: 32 beats. no_rw_check: its head (frp) and the beat written (fwp) meet only empty, where the head is not
	// used, or full, where no beat can come (requests keep fn + pend + n_q within 32), and the texture path reads its
	// chunk out only after its last beat; without it Quartus would not infer the MLAB and built 2,048 flip-flops with
	// their 32:1 read multiplexers (about 1,000 ALMs; found by a review of the synthesis report, 2026-12-04)
	(* ramstyle = "MLAB, no_rw_check" *) logic [63:0] fm [0:31];
	logic [5:0]  fwp, frp;
	logic [5:0]  pend;                  // beats asked for and not yet come
	wire  [5:0]  fn = fwp - frp;        // beats in the FIFO
	logic        half;                 // FIFO path: the high longword of the head beat is next; T32: the same, written
	logic [5:0]  wleft;                 // texture path: beats of the write burst still to give
	logic [5:0]  cbeats;                // texture path: source beats of the chunk

	// the burst that may be asked for next: up to 16 beats, within the source's 128-byte line (and the destination's)
	logic [4:0] n_src, n_dst, n_go;
	// registered (81 MHz): its inputs change only when a burst is asked for or the destination moves, and no burst is
	// asked for in the clock after (settle)
	logic [4:0] n_q;
	logic       settle;
	logic       rq;
	always_comb
	begin
		n_src = 5'd16 - {1'b0, src_w[3:0]};
		// T32: the chunk's 2n longwords stay within 32 (so within a bank); one subtract (2026-12-25, room)
		n_dst = 5'd16 - ((path == P_T64) ? {1'b0, dst_w[3:0]} : (path == P_T32) ? {1'b0, dst_w[4:1]} : 5'd0);
		n_go = (n_src < n_dst) ? n_src : n_dst;
		if ({17'd0, n_go} > rd_left) n_go = rd_left[4:0];
	end

	wire rd_take = m_rd && !m_busy;
	wire wr_take = m_we && !m_busy;
	wire pop_ta = (st == S_FIFO) && ta_valid && ta_ready;
	wire [63:0] head = fm[frp[4:0]];

	assign ta_valid = (st == S_FIFO) && (fn != 6'd0) && (path == P_POLY);
	assign ta_data = half ? head[63:32] : head[31:0];
	// a YUV-path word is taken here and dropped
	wire pop_yuv = (st == S_FIFO) && (fn != 6'd0) && (path == P_YUV);
	wire step = (path == P_YUV) ? pop_yuv : pop_ta;

	assign busy = (st != S_IDLE);
	// the beats in flight after this clock (S_FIFO, S_TWAIT)
	wire  [5:0]  pend_n = pend + (rd_take ? {1'b0, n_q} : 6'd0) - {5'd0, m_rvalid};
	// the bytes moved: len itself (2026-12-25, room: a register took it at S_END). Its one reader, cpu_bridge.sv,
	// takes it with done, and len changes only at the next start, which comes after done (SB_C2DST is still 1 then).
	assign moved = len;
	// synthesis translate_off
	logic [31:0] moved_q;               // (the register it was, to check that)
	always_ff @(posedge clk)
	begin
		if (st == S_END) moved_q <= len;
		if (done && moved != moved_q) $fatal(1, "holly_ch2: the bytes moved differ at done");
	end
	// synthesis translate_on

	always_comb
	begin
		m_rd = 1'b0; m_we = 1'b0;
		m_addr = MAIN_BASE + {5'd0, src_w};
		m_burst = 8'd0;
		m_wdata = head;
		m_be = 8'hFF;
		case (st)
			S_FIFO, S_TRD: m_rd = rq;
			S_TWR:
			begin
				m_we = 1'b1;
				m_burst = (path == P_T32) ? {2'd0, cbeats} << 1 : {2'd0, cbeats};
				if (path == P_T64)
					m_addr = VRAM_BASE + {6'd0, dst_w[19:0]};
				else
				begin
					m_addr = VRAM_BASE + {6'd0, dst_w[19:0]};
					m_wdata = half ? {head[63:32], head[63:32]} : {head[31:0], head[31:0]};
					m_be = dst_w[20] ? 8'hF0 : 8'h0F;
				end
			end
			default: ;
		endcase
		if (st == S_FIFO || st == S_TRD) m_burst = {3'd0, n_q};
	end

	always_ff @(posedge clk)
	begin
		done <= 1'b0;
		n_q <= n_go;
		settle <= rd_take || (st == S_IDLE) || (st == S_TWR);
		// the request, a register (it went into the arbiter's choice of master, which decides every master's busy)
		if (rd_take || (st != S_FIFO && st != S_TRD)) rq <= 1'b0;
		else if (!settle && !rq)
			rq <= (rd_left != 22'd0) && ((st == S_FIFO) ? ({1'b0, fn} + {1'b0, pend} + {2'd0, n_q} <= 7'd32) : (pend == 6'd0));
		if (m_rvalid)
		begin
			fm[fwp[4:0]] <= m_rdata;
			fwp <= fwp + 6'd1;
		end
		// a burst asked for (S_FIFO, S_TRD: m_rd only there): one adder each for the source's progress (2026-12-25, room:
		// both states had their own)
		if (rd_take)
		begin
			src_w <= src_w + {16'd0, n_q};
			rd_left <= rd_left - {17'd0, n_q};
		end
		case (st)
			S_IDLE:
				if (start)
				begin
					len <= {8'd0, c2dlen[23:5], 5'd0};
					stat0 <= c2dstat;
					src_w <= sar2[23:3] & 21'h1FFFFC;
					rd_left <= {1'b0, c2dlen[23:5], 2'd0};
					half <= 1'b0;
					fwp <= 6'd0; frp <= 6'd0; pend <= 6'd0;
					if ((dmaor & 32'hFFFF8201) != 32'h0000_8201)
						;                                       // as Flycast: nothing at all
					else if (sar2[28:26] != 3'd3)
					begin
						rd_left <= '0;
						len <= '0;
						path <= P_POLY;
						st <= S_END;
					end
					else if (!c2dstat[24])
					begin
						path <= c2dstat[23] ? P_YUV : P_POLY;
						st <= (c2dlen[23:5] == 19'd0) ? S_END : S_FIFO;
					end
					else
					begin
						if (c2dstat[25] ? !lmmode1 : !lmmode0)
						begin
							path <= P_T64;
							dst_w <= {1'b0, c2dstat[22:5], 2'd0};
						end
						else
						begin
							path <= P_T32;
							dst_w <= {c2dstat[22:5], 3'd0};
						end
						st <= (c2dlen[23:5] == 19'd0) ? S_END : S_TRD;
					end
				end
			S_FIFO:
			begin
				pend <= pend_n;
				if (step)
				begin
					half <= !half;
					if (half) frp <= frp + 6'd1;
				end
				if (rd_left == 22'd0 && pend == 6'd0 && fn == 6'd0 && !m_rvalid)
					st <= S_END;
			end
			S_TRD:
				if (rd_take)
				begin
					pend <= {1'b0, n_q};
					cbeats <= {1'b0, n_q};
					st <= S_TWAIT;
				end
			S_TWAIT:
			begin
				pend <= pend_n;                         // (pend - m_rvalid: no burst is asked for here)
				if (pend == 6'd1 && m_rvalid)
				begin
					wleft <= (path == P_T32) ? cbeats << 1 : cbeats;
					half <= 1'b0;
					st <= S_TWR;
				end
			end
			S_TWR:
				if (wr_take)
				begin
					if (path == P_T64)
						frp <= frp + 6'd1;
					else
					begin
						half <= !half;
						if (half) frp <= frp + 6'd1;
					end
					wleft <= wleft - 6'd1;
					if (wleft == 6'd1)
					begin
						dst_w <= dst_w + ((path == P_T32) ? {15'd0, cbeats} << 1 : {15'd0, cbeats});
						st <= (rd_left == 22'd0) ? S_END : S_TRD;
					end
				end
			S_END:
			begin
				done <= 1'b1;
				// the texture paths' end above 0xA4000000 (T64) or 0xA5000000 (T32): one adder (2026-12-25, room: one each)
				stat_end <= path[1] ? {7'h52, path[0], 24'd0} + {8'd0, stat0[23:5], 5'd0} + len : stat0;
				st <= S_IDLE;
			end
			default: st <= S_IDLE;
		endcase
		if (rst)
		begin
			st <= S_IDLE;
			fwp <= 6'd0; frp <= 6'd0; pend <= 6'd0;
		end
	end
endmodule
`default_nettype wire

// SPDX-License-Identifier: GPL-3.0-or-later
// The core as sys_top sees it: emu (mister/WesternGun.sv) with the real hps_io
// and arcade_video of mister/sys/, for vl_shell.cpp. The PLL and the sound are
// left out: neither has a part in the picture. Simulation only; run by
// tests/run_direct_video.py.
module pll(input refclk, input rst, output outclk_0, output outclk_1);
	assign outclk_0 = refclk;
	assign outclk_1 = 1'b0;
endmodule

module westerngun_sound #(
	parameter SOUND_ENGINE = 0, parameter integer CLK_HZ = 0, parameter integer SND_HZ = 0
) (
	input clk, rst, clk_snd,
	input FOOTSTEPS_L, FOOTSTEPS_R, CACTUS_SOUND, CONN4, CONN37, CONN40, ROCK_HIT_n,
	output [7:0] pins, output signed [15:0] audio
);
	assign pins = 8'd0;
	assign audio = 16'sd0;
endmodule

module vl_shell(
	input         clk,
	input  [15:0] io_din,
	input         io_strobe, io_enable,
	output [15:0] io_dout,
	output        CE_PIXEL, VGA_HS, VGA_VS, VGA_DE
);
	wire [45:0] HPS_BUS;
	// The picture as sys_top hands it to hps_io for measuring; the 100 MHz
	// clock is clk here.
	assign HPS_BUS[45:38] = {1'b0, 1'b0, clk, clk, CE_PIXEL, VGA_DE, VGA_HS, VGA_VS};
	assign HPS_BUS[35:33] = {1'b0, io_enable, io_strobe};
	assign HPS_BUS[31:16] = io_din;
	assign io_dout = HPS_BUS[15:0];
	emu emu(.CLK_50M(clk), .RESET(1'b0), .HPS_BUS(HPS_BUS), .CE_PIXEL(CE_PIXEL),
		.VGA_HS(VGA_HS), .VGA_VS(VGA_VS), .VGA_DE(VGA_DE));
endmodule

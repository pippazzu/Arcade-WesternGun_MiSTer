// SPDX-License-Identifier: GPL-3.0-or-later
// Direct Video: does MiSTer know where the picture is after an OSD change?
//
// Main_MiSTer reads the picture's place and size (command 0x23) only when the
// count in its first word has moved, and passes them to a Direct Video scaler
// (video.cpp, get_video_info and spd_config_update). This does the same, and
// compares what MiSTer holds with the picture on the VGA pins, before and
// after one OSD setting is changed.
//
// Usage: vl_shell <direct video> <status bit> <first value> <clocks into the picture> <reports wanted>
#include "Vvl_shell.h"
#include <cstdio>
#include <cstdlib>
double sc_time_stamp() { return 0; }
static Vvl_shell *t;
static const long long FRAME = 455 * 262 * 8;
static int bad = 0;

// The picture on the pins, over the last whole frame
struct Pic { int h, v, samples, lines, uneven; };
static Pic cur, last;
static int vs, hs, de, since_hs, since_vs, line_first, line_samples;
static long long now, frame_start, frame_len;

static void tick() {
	t->clk = 0; t->eval(); t->clk = 1; t->eval(); now++;
	since_hs++;
	if (hs && !t->VGA_HS) { since_hs = 0; since_vs++; }
	if (t->VGA_DE && !de) { line_first = since_hs; line_samples = 0; if (!cur.lines) cur.v = since_vs; }
	if (t->VGA_DE) line_samples++;
	if (!t->VGA_DE && de) {
		if (cur.lines && (cur.h != line_first || cur.samples != line_samples)) cur.uneven++;
		cur.h = line_first; cur.samples = line_samples; cur.lines++;
	}
	if (vs && !t->VGA_VS) {
		frame_len = now - frame_start; frame_start = now;
		last = cur; cur = Pic{0, 0, 0, 0, 0}; since_vs = 0;
	}
	vs = t->VGA_VS; hs = t->VGA_HS; de = t->VGA_DE;
}
static void run(long long n) { while (n--) tick(); }
static int word(int w) { t->io_din = w; t->io_strobe = 1; tick(); t->io_strobe = 0; tick(); return t->io_dout; }
static void option(int bit, int value) {
	t->io_enable = 1; word(0x1e);
	for (int i = 0; i < 8; i++) word(bit / 16 == i && value ? 1 << (bit % 16) : 0);
	t->io_enable = 0; run(4);
}

// What MiSTer holds: read again only when the count has moved
struct Told { int count, width, height, rep, h, v; };
static Told told = {-1, 0, 0, 0, 0, 0};
static int reports = 0;
static void poll() {
	int w[19];
	t->io_enable = 1; word(0x23);
	for (int i = 1; i < 19; i++) w[i] = word(0) & 0xffff;
	t->io_enable = 0; run(4);
	if (w[1] == told.count) return;
	told = Told{w[1], w[2], w[4], w[16], w[17], w[18]};
	reports++;
}
static void frames(int n) {
	while (n--) {
		long long f = frame_start;
		while (frame_start == f) tick();
		run(FRAME / 2); poll();
	}
}
static void look(const char *when) {
	bool ok = told.width * told.rep == last.samples && told.height == last.lines
		&& told.h == last.h && told.v == last.v && !last.uneven && frame_len == FRAME;
	bad += !ok;
	printf("  %s %s: MiSTer holds %d x %d from %d, %d; picture %d x %d from %d, %d; %d reports\n",
		ok ? "ok  " : "FAIL", when, told.width * told.rep, told.height, told.h, told.v,
		last.samples, last.lines, last.h, last.v, reports);
}
int main(int c, char **v) {
	if (c < 6) return 2;
	int dv = atoi(v[1]), bit = atoi(v[2]), first = atoi(v[3]), want = atoi(v[5]);
	long long phase = atoll(v[4]);
	t = new Vvl_shell;
	run(1000);
	t->io_enable = 1; word(0x01); word(dv << 10); t->io_enable = 0; run(4);
	option(bit, first);
	frames(20);
	look("before");
	reports = 0;
	long long f = frame_start;
	while (frame_start == f) tick();
	run(phase);
	option(bit, !first);
	frames(20);
	// Without Direct Video no one uses the place, and a report would only
	// make MiSTer set its video mode again
	if (dv) look("after ");
	if (reports != want) { bad++; printf("  FAIL %d reports after the change, want %d\n", reports, want); }
	return bad != 0;
}

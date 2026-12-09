// Kiểm tra hàm diemBieuDo() (lọc ngày cho biểu đồ) lấy thẳng từ web/static/index.html.
// Chạy: node tests/chart_filter.test.js web/static/index.html   (pytest tự gọi qua test_chart_filter.py)
const fs = require("fs"), assert = require("assert");
const html = fs.readFileSync(process.argv[2], "utf8");
const lay = (re) => { const m = html.match(re); if (!m) throw new Error("không tìm thấy " + re); return m[0]; };
eval(lay(/const ddmm = [^\n]+/).replace("const ", "global.") );
eval(lay(/function diemBieuDo[\s\S]*?\n}\n/).replace("function diemBieuDo", "global.diemBieuDo = function"));

const R = (ngay, ty_gia, ghi_luc, kieu = "Tự động") => ({ ngay, ty_gia, ghi_luc, kieu, so_lan: 1 });
const rows = [
  R("2026-10-01", 25000, "2026-10-01 08:00:00"),          // ngoài 30 ngày, trong 90 ngày
  R("2026-11-11", 25500, "2026-11-11 08:00:00"),          // đúng mốc đầu 30 ngày (10/12 - 29)
  R("2026-11-10", 25400, "2026-11-10 08:00:00"),          // ngay trước mốc 30 ngày
  R("2026-12-04", 25900, "2026-12-04 08:00:00"),          // mốc đầu 7 ngày (10/12 - 6)
  R("2026-12-03", 25800, "2026-12-03 08:00:00"),          // ngay trước mốc 7 ngày
  R("2026-12-09", 26100, "2026-12-09 18:40:21", "Thủ công"),
  R("2026-12-09", 26005.75, "2026-12-09 08:00:00"),       // cùng ngày nhưng GHI SỚM HƠN (thứ tự bị đảo)
  R("2026-12-10", 26012.4, "2026-12-10 07:25:00"),
  R("2026-12-10", 26005.75, "2026-12-10 00:05:00"),       // hôm nay, thứ tự đảo
  R("2026-12-10", 26020, "2026-12-10 10:12:00", "Thủ công"),
  R("2026-12-10", 99999, "", "Tự động"),                  // Ghi lúc hỏng → bỏ ở chế độ Trong ngày
  { ngay: "rác", ty_gia: 1, ghi_luc: "" },                // ngày hỏng → bỏ
  { ngay: "2026-12-08", ty_gia: "27.005,76", ghi_luc: "2026-12-08 08:00:00" },  // tỷ giá là chữ → bỏ
];
const HOM_NAY = "2026-12-10";
const ngays = (r) => r.pts.map((p) => p.r.ngay);
let n = 0; const ok = (ten, fn) => { fn(); n++; console.log("  ✓", ten); };

ok("7 ngày: 04/12 → 10/12 (tính cả hôm nay), loại 03/12", () => {
  assert.deepStrictEqual(ngays(diemBieuDo(rows, 7, HOM_NAY)), ["2026-12-04", "2026-12-09", "2026-12-10"]);
});
ok("30 ngày: gồm 11/11, loại 10/11", () => {
  const d = ngays(diemBieuDo(rows, 30, HOM_NAY));
  assert.ok(d.includes("2026-11-11") && !d.includes("2026-11-10") && !d.includes("2026-10-01"));
});
ok("90 ngày: gồm 01/10", () => assert.ok(ngays(diemBieuDo(rows, 90, HOM_NAY)).includes("2026-10-01")));
ok("Mỗi ngày lấy dòng có Ghi lúc MUỘN NHẤT, không theo thứ tự dòng", () => {
  const p = diemBieuDo(rows, 7, HOM_NAY).pts;
  assert.strictEqual(p.find((x) => x.r.ngay === "2026-12-09").v, 26100);   // 18:40 thắng 08:00
  assert.strictEqual(p.find((x) => x.r.ngay === "2026-12-10").v, 26020);   // 10:12 là muộn nhất
});
ok("Các ngày sắp tăng dần, trục thời gian tăng dần", () => {
  const p = diemBieuDo(rows, 90, HOM_NAY).pts;
  for (let i = 1; i < p.length; i++) assert.ok(p[i].t > p[i - 1].t);
});
ok("Bỏ dòng ngày hỏng và tỷ giá dạng chữ", () => {
  const d = ngays(diemBieuDo(rows, 90, HOM_NAY));
  assert.ok(!d.includes("rác") && !d.includes("2026-12-08"));
});
ok("Tuỳ chọn 03/12 → 09/12 (gồm cả 2 đầu mút)", () => {
  assert.deepStrictEqual(ngays(diemBieuDo(rows, "custom", HOM_NAY, "2026-12-03", "2026-12-09")),
                         ["2026-12-03", "2026-12-04", "2026-12-09"]);
});
ok("Tuỳ chọn chọn ngược (đến < từ) tự đảo lại", () => {
  assert.deepStrictEqual(ngays(diemBieuDo(rows, "custom", HOM_NAY, "2026-12-09", "2026-12-03")),
                         ["2026-12-03", "2026-12-04", "2026-12-09"]);
});
ok("Tuỳ chọn chỉ chọn 'Từ ngày' → tới hết dữ liệu", () => {
  assert.deepStrictEqual(ngays(diemBieuDo(rows, "custom", HOM_NAY, "2026-12-09", "")), ["2026-12-09", "2026-12-10"]);
});
ok("Tuỳ chọn khoảng không có dữ liệu → rỗng + mô tả đúng", () => {
  const r = diemBieuDo(rows, "custom", HOM_NAY, "2026-12-05", "2026-12-06");
  assert.strictEqual(r.pts.length, 0); assert.strictEqual(r.moTa, "từ 05/12/2026 đến 06/12/2026");
});
ok("Trong ngày: chỉ dòng hôm nay, theo Ghi lúc tăng dần, bỏ Ghi lúc hỏng", () => {
  const r = diemBieuDo(rows, 1, HOM_NAY);
  assert.deepStrictEqual(r.pts.map((p) => p.r.ghi_luc.slice(11, 16)), ["00:05", "07:25", "10:12"]);
  assert.deepStrictEqual(r.pts.map((p) => p.v), [26005.75, 26012.4, 26020]);
});
ok("Trong ngày: trục từ 00:00 tới 24:00, mọi điểm nằm trong khoảng", () => {
  const r = diemBieuDo(rows, 1, HOM_NAY);
  assert.strictEqual(r.t1 - r.t0, 864e5);
  r.pts.forEach((p) => assert.ok(p.t >= r.t0 && p.t < r.t1));
  assert.strictEqual(r.pts[0].t - r.t0, 5 * 60e3);                         // 00:05 cách 00:00 đúng 5 phút
});
ok("Trong ngày khi hôm nay chưa có dữ liệu → rỗng", () => {
  assert.strictEqual(diemBieuDo(rows, 1, "2026-12-11").pts.length, 0);
});
ok("Đổi múi giờ máy (TZ khác) không làm lệch ngày ở chế độ N ngày", () => {
  assert.deepStrictEqual(ngays(diemBieuDo(rows, 7, HOM_NAY)), ["2026-12-04", "2026-12-09", "2026-12-10"]);
});
console.log(`\n${n} kiểm tra đều đạt (TZ=${process.env.TZ || "mặc định của máy"})`);

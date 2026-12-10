/**
 * LỊCH TỰ ĐỘNG cho bản deploy: mỗi ngày 1 lần (khoảng 08:00 giờ VN) gọi GitHub Actions chạy exchange_rate.py.
 * Dán vào Google Sheet: Tiện ích mở rộng → Apps Script (cùng dự án với Menu.gs).
 *
 * Vì sao dùng Apps Script: lịch cron của GitHub hay trễ / bỏ lượt, còn trigger của Apps Script chạy đều.
 * Đoạn mã này KHÔNG lấy tỷ giá – nó chỉ bấm "Run workflow" kèm kieu = tu_dong,
 * nên Sheet ghi "Tự động" (cột Số lần tự động) và công tắc Bật/Tắt vẫn có tác dụng.
 *
 * Cài 1 lần:
 *   1. Cài đặt dự án → Thuộc tính tập lệnh → thêm GITHUB_TOKEN = token GitHub (quyền Actions: Read and write).
 *   2. Chọn hàm caiDatLich → Chạy → cấp quyền.
 * Gỡ lịch: chạy hàm goLich.  Xem lịch: chạy hàm xemLich (kết quả ở Nhật ký thực thi).
 */

const GH_REPO = 'phuthao/ty-gia-usd-vnd';   // chủ/tên repo
const GH_WORKFLOW = 'exchange-rate.yml';     // file trong .github/workflows
const GH_NHANH = 'main';
const GIO_CHAY = 8;                          // giờ chạy mỗi ngày (0–23, giờ VN). Google chạy lệch ±15 phút
const MUI_GIO = 'Asia/Ho_Chi_Minh';

function caiDatLich() {
  goLich();                                  // xoá lịch cũ để không bị chạy đôi
  ScriptApp.newTrigger('goiGithub').timeBased()
    .everyDays(1).atHour(GIO_CHAY).nearMinute(0).inTimezone(MUI_GIO)   // ← lịch: mỗi ngày lúc GIO_CHAY giờ
    .create();
  console.log(`Đã cài lịch: mỗi ngày khoảng ${GIO_CHAY}:00 (giờ VN) gọi GitHub Actions (${GH_REPO}).`);
  console.log('Muốn thử ngay: chọn hàm goiGithub → Chạy (sẽ tính 1 lần Tự động).');
}

function goLich() {
  ScriptApp.getProjectTriggers()
    .filter(t => t.getHandlerFunction() === 'goiGithub')
    .forEach(t => ScriptApp.deleteTrigger(t));
  console.log('Đã gỡ lịch tự động.');
}

function xemLich() {
  const n = ScriptApp.getProjectTriggers().filter(t => t.getHandlerFunction() === 'goiGithub').length;
  console.log(n ? `Đang có lịch: mỗi ngày khoảng ${GIO_CHAY}:00 (giờ VN).` : 'Chưa cài lịch (chạy caiDatLich).');
}

/** Trigger gọi hàm này mỗi ngày lúc GIO_CHAY giờ. Lỗi thì ném ra để Apps Script gửi email báo lỗi. */
function goiGithub() {
  const token = PropertiesService.getScriptProperties().getProperty('GITHUB_TOKEN');
  if (!token) throw new Error('Thiếu GITHUB_TOKEN trong Cài đặt dự án → Thuộc tính tập lệnh.');
  const res = UrlFetchApp.fetch(
    `https://api.github.com/repos/${GH_REPO}/actions/workflows/${GH_WORKFLOW}/dispatches`, {
      method: 'post',
      contentType: 'application/json',
      headers: {
        Authorization: 'Bearer ' + token,
        Accept: 'application/vnd.github+json',
        'X-GitHub-Api-Version': '2022-11-28',
      },
      payload: JSON.stringify({ ref: GH_NHANH, inputs: { kieu: 'tu_dong' } }),
      muteHttpExceptions: true,
    });
  const code = res.getResponseCode();
  if (code !== 204) {
    const goiY = code === 401 ? 'Token sai hoặc đã hết hạn → tạo token mới.'
      : code === 403 || code === 404 ? 'Token chưa có quyền Actions: Read and write trên repo, hoặc sai GH_REPO / GH_WORKFLOW.'
      : '';
    throw new Error(`GitHub trả ${code}: ${res.getContentText().slice(0, 300)} ${goiY}`);
  }
  console.log('Đã gọi GitHub Actions (Tự động).');
}

/**
 * LỊCH TỰ ĐỘNG cho bản deploy: cứ 5 phút gọi GitHub Actions chạy exchange_rate.py.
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
const LICH_PHUT = 5;                         // Apps Script chỉ nhận 1, 5, 10, 15 hoặc 30

function caiDatLich() {
  goLich();                                  // xoá lịch cũ để không bị chạy đôi
  ScriptApp.newTrigger('goiGithub').timeBased().everyMinutes(LICH_PHUT).create();
  goiGithub();                               // chạy thử ngay 1 lần: lỗi token/repo thì báo luôn
  console.log(`Đã cài lịch: mỗi ${LICH_PHUT} phút gọi GitHub Actions (${GH_REPO}).`);
}

function goLich() {
  ScriptApp.getProjectTriggers()
    .filter(t => t.getHandlerFunction() === 'goiGithub')
    .forEach(t => ScriptApp.deleteTrigger(t));
  console.log('Đã gỡ lịch tự động.');
}

function xemLich() {
  const n = ScriptApp.getProjectTriggers().filter(t => t.getHandlerFunction() === 'goiGithub').length;
  console.log(n ? `Đang có lịch: mỗi ${LICH_PHUT} phút.` : 'Chưa cài lịch (chạy caiDatLich).');
}

/** Trigger gọi hàm này mỗi LICH_PHUT phút. Lỗi thì ném ra để Apps Script gửi email báo lỗi. */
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

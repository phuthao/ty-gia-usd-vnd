/**
 * Menu BẬT / TẮT cho chương trình Python.
 * Dán vào Google Sheet: Tiện ích mở rộng → Apps Script.
 *
 * Đoạn mã này KHÔNG lấy tỷ giá. Nó chỉ lưu trạng thái vào "developer metadata" ẩn của Sheet
 * (không tạo tab, nhân viên không sửa nhầm được). Trước mỗi lần chạy, exchange_rate.py đọc trạng thái này.
 * Khoá dữ liệu và định dạng phải khớp với META_KEY trong exchange_rate.py.
 */

const META_KEY = 'tygia_trang_thai';

function onOpen() {
  SpreadsheetApp.getUi().createMenu('💱 Tỷ giá')
    .addItem('▶️ BẬT chạy tự động', 'batTuDong')
    .addItem('⏹️ TẮT chạy tự động', 'tatTuDong')
    .addSeparator()
    .addItem('ℹ️ Xem trạng thái', 'xemTrangThai')
    .addToUi();
}

/* ---------------- Các nút trên menu ---------------- */

function batTuDong() {
  ghiTrangThai_({ trang_thai: 'BAT' });
  SpreadsheetApp.getUi().alert('▶️ Đã BẬT. Hệ thống sẽ tự lấy tỷ giá theo lịch.');
}

function tatTuDong() {
  ghiTrangThai_({ trang_thai: 'TAT' });
  SpreadsheetApp.getUi().alert('⏹️ Đã TẮT. Hệ thống sẽ không tự chạy cho đến khi bạn bấm BẬT.');
}

function xemTrangThai() {
  SpreadsheetApp.getUi().alert('Trạng thái hiện tại', moTa_(docTrangThai_()), SpreadsheetApp.getUi().ButtonSet.OK);
}

function moTa_(tt) {
  if (tt.trang_thai === 'TAT') return '⏹️ Đang TẮT.\nVào menu 💱 Tỷ giá → BẬT để chạy lại.';
  return '▶️ Đang BẬT – hệ thống tự lấy tỷ giá theo lịch.';
}

/* ---------------- Lưu trạng thái (developer metadata) ---------------- */

function docTrangThai_() {
  const found = SpreadsheetApp.getActive().createDeveloperMetadataFinder().withKey(META_KEY).find();
  if (!found.length) return { trang_thai: 'BAT' };
  try { return JSON.parse(found[0].getValue() || '{}'); } catch (e) { return { trang_thai: 'BAT' }; }
}

function ghiTrangThai_(tt) {
  tt.cap_nhat_luc = new Date().toISOString();
  const value = JSON.stringify(tt);
  const ss = SpreadsheetApp.getActive();
  const found = ss.createDeveloperMetadataFinder().withKey(META_KEY).find();
  if (found.length) {
    found[0].setValue(value);
    found.slice(1).forEach(m => m.remove()); // dọn bản trùng nếu có
  } else {
    ss.addDeveloperMetadata(META_KEY, value, SpreadsheetApp.DeveloperMetadataVisibility.DOCUMENT);
  }
}

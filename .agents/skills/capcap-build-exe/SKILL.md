---
name: capcap-build-exe
description: Build or update an existing CapCap Windows EXE bundle in place, reuse PyInstaller build state, and diagnose missing Python packages or DLLs.
---

# Cập nhật CapCap.exe

Dùng skill này khi sửa lỗi đóng gói hoặc cập nhật bản EXE của CapCap. Bản cài đang dùng giữ một đường dẫn cố định. Mỗi lần build tạo bản ứng viên trong cùng một thư mục staging cố định để kiểm tra trước khi cập nhật.

## Xác định bản đang dùng

- Lấy đường dẫn EXE từ yêu cầu, tiến trình CapCap đang chạy hoặc shortcut người dùng chỉ định. Xác định checkout cần build theo thay đổi được yêu cầu. Nếu có nhiều bản, kiểm tra đường dẫn trước khi chọn đích. Không tự chọn bản mới nhất trong `dist`.
- Kiểm tra `CapCap.spec`, môi trường `venv` của CapCap và cấu trúc bundle đang dùng. Bản PyInstaller onedir gồm `CapCap.exe` và `_internal`. Dữ liệu bên cạnh EXE như `.env`, `projects`, `recent_projects.json`, `models`, `bin` và cache cần được giữ lại.

## Sửa lỗi thiếu thư viện

- Lấy nguyên văn lỗi, traceback, tên module hoặc DLL và chức năng gây lỗi từ hộp thoại hay `temp/capcap_runtime.log`. Phân biệt lỗi trong môi trường build với lỗi chỉ xảy ra trong bản đóng gói. Nếu lỗi thuộc bản cũ, xác nhận đúng đường dẫn EXE.
- Với lỗi Python, kiểm tra import bằng chính interpreter dùng để chạy PyInstaller. Sau đó kiểm tra PyInstaller hook, `hiddenimports` và dữ liệu gói nếu import được từ source nhưng lỗi trong EXE. Với lỗi DLL, kiểm tra kiến trúc, phiên bản và cả DLL phụ thuộc. Dùng thư viện từ môi trường đã xác định hoặc từ bộ cài chính thức tương ứng.
- Xác minh ảnh hưởng của cảnh báo build bằng đúng chức năng bị lỗi. Ví dụ, mở được cửa sổ chỉ xác nhận khởi động. Lỗi module khi chạy TTS cần thử TTS trên dữ liệu thử ngắn. Khi chưa có lỗi cụ thể hoặc chưa tái hiện được, ghi rõ phần chưa xác minh và giữ bản đang dùng.
- Nếu cần kiểm tra GPU, sau khi PyInstaller hoàn tất, kiểm tra staging có CUDA Acceleration Pack tương thích ở `bin/cuda12_fw` cạnh EXE. Lấy pack từ bản CapCap đã xác minh hoặc qua Manage Resources. Sau đó kiểm tra launcher báo `CUDA ready` và thử Faster-Whisper với `device="cuda"`.

## Build production tăng dần và cập nhật

Luôn build CapCap bằng cấu hình production windowed (`CAPCAP_WINDOWED_BUILD=1`). Dùng staging để kiểm tra. Bàn giao bản production tại thư mục cài đặt đã xác định. Nếu chưa có đích production, dùng `dist/capcap-production/CapCap` làm đích cố định.

Trước khi chạy PyInstaller, kiểm tra thư mục staging cũ. Nếu cần dùng lại tài nguyên đã tải, sao lưu `models`, `bin` và các thư mục tài nguyên tải thêm ra ngoài thư mục output mà PyInstaller sẽ thay. Sau khi build, phục hồi các file còn thiếu từ bản sao. Mở Manage Resources để kiểm tra trạng thái thực tế của các model và voice đã phục hồi.

1. Build trên Windows từ checkout đã xác định, bằng Python trong `venv` của CapCap. Dùng lại `--workpath` và thư mục staging giữa các lần build. Chỉ dùng `--clean` khi có căn cứ cache build gây lỗi. Ví dụ cho PowerShell từ repo root, sau khi kích hoạt `venv`:

   ```powershell
   $env:CAPCAP_WINDOWED_BUILD = '1'
   python -m PyInstaller --noconfirm --workpath build/capcap-update --distpath dist/capcap-production-stage CapCap.spec
   ```

2. Thử `dist/capcap-production-stage/CapCap/CapCap.exe --multi` để mở ứng viên song song. Kiểm tra đúng đường dẫn tiến trình, cửa sổ chính, runtime log và chức năng đã báo lỗi. Nếu cần model đang có ở bản dùng thật, dùng bản sao cho bài thử. Không chuyển project đang làm vào staging.
3. So sánh ứng viên với đích. Chỉ thay `CapCap.exe` nếu mọi file do build quản lý trong `_internal` đều có cùng đường dẫn và cùng SHA-256. Nếu có thay đổi, cập nhật EXE và phần bundle tương ứng từ cùng một lần build. Chỉ xóa file cũ khi xác nhận file đó thuộc manifest build trước. Kiểm tra nguồn và đích đã resolve đúng trước khi di chuyển hay xóa file.
4. Trước khi thay, bảo đảm bản đích đã đóng và các file có thể ghi. Giữ bản sao của EXE và các file runtime sắp thay hoặc xóa để có thể rollback. Cập nhật đúng đường dẫn đang dùng. Nếu cập nhật dở hoặc smoke test sau cập nhật thất bại, phục hồi bản sao và kiểm tra lại bản đã phục hồi.
5. Sau khi cập nhật, kiểm tra lại `Recent Projects`, `Manage Resources` và trạng thái GPU nếu bản đang dùng có CUDA. Khi tạo đích production lần đầu, dùng dữ liệu từ bản cũ đã xác định để giữ project, danh sách mở gần đây, model và cấu hình. Giữ nguyên dữ liệu nguồn, kiểm tra các project trùng tên trước khi nhập.
6. Sau mỗi lần build thành công, xác nhận file `CapCap.exe` tồn tại và đặt link Markdown với đường dẫn tuyệt đối đến file này ở đầu câu trả lời cuối. Ưu tiên link đến EXE production. Nếu chưa thể bàn giao production do kiểm tra thất bại, ghi rõ kết quả và đánh dấu đường dẫn ứng viên là staging. Báo phạm vi cập nhật và vị trí rollback nếu có.

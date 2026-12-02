# pj7-nand-enablement-agent

PJ7 示範如何替模擬 NAND 韌體加入新型號。Python 讀取 PJ6 匯出的規格，找到 C++ 型號對照表，產生 patch，在暫存目錄編譯，再透過 C++ 的 `lookup(model)` 逐欄讀回比對。範例保留既有 Samsung SIM-A，同時加入 Micron SIM-B。

## 跑一次

環境需要 Python 3.10+、支援 C++17 的 `c++` 編譯器，以及用來檢查 patch 的 Git。Linux 或 WSL 可直接執行。預設流程使用 Python 標準函式庫，離線即可操作。

```sh
python3 main.py
python3 -m unittest discover -s tests -v
```

成功時會列印結果目錄 `output/run-…/`。`enablement.patch` 是可用 Git 套用的差異檔，`trace.json` 記錄修改位置、欄位對應、引用頁碼和兩個型號的驗證結果。每次執行會建立獨立目錄。

## 跟著一個數字看程式

1. 在 `examples/micron.json` 找 `timing.tWP`。PJ6 記錄來源在第 2 頁，條件是 `demo-mode-B`，最小寫入脈衝寬度是 20 ns。
2. `metadata.py` 檢查欄位、指令位元組、時序單位已換算的數值及來源。`planner.py` 將 `timing.tWP` 對到 C++ 的 `t_wp`。
3. `main.py` 在 `firmware/` 搜尋唯一的插入標記，從欄位產生新的 C++ 表格項目。打開 patch 就能看到 Micron 的 `{"min", 20.0, "demo-mode-B"}`。
4. `tests/read_profile.cpp` 從剛編譯的程式讀回 SIM-A 和 SIM-B。Python 比對每款的 8 個欄位，包含型號、廠商、3 組指令與 3 組時序。Samsung 的 `t_wp` 應維持 15 ns。
5. `tests/test_agent.py` 有一個反例。若產生的 C++ 誤填 21 ns，程式仍能編譯，但讀回比對會指出 SIM-B 的 `timing.tWP` 有誤。

兩份 JSON 都由 [PJ6 的合成教材](https://github.com/jas1123kimo/pj6-nand-spec-intelligence/tree/f75d066e41a373447f4e63b7a3589e34b83b90ff/data) 實際匯出。可把新的 PJ6 `extract --out` 檔案傳入：

```sh
python3 main.py path/to/pj6-export.json
```

## 使用 OpenAI 配對欄位

在環境中設定 `OPENAI_API_KEY`，再執行：

```sh
python3 -m pip install -r requirements.txt
python3 main.py --model gpt-4.1-mini
```

`planner.py` 透過 OpenAI Responses API 傳送 `firmware/registry.hpp` 的內容與 PJ6 的規格欄位名稱。模型用 `map_profile_fields` 回傳配對，例如 `t_wp` 對應 `timing.tWP`。Python 檢查配對後，從 JSON 取出實際數值，產生 patch 並編譯讀回。不帶 `--model` 時使用離線的固定對照表。

範例的自動測試用模擬回應檢查工具呼叫成功與錯配的情境。整套流程驗證的是合成資料和主機端 C++ 查表行為，實體 NAND 的電氣時序與晶片操作需另行驗證。

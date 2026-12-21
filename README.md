# Taiwan Ocean Analytics

台灣近海環境分析平台：以 Open-Meteo Marine API 的真實逐時海洋模式預報，比較基隆、花蓮和高雄近海未來七日的海浪高度、海浪週期與海表溫度。

## 功能

- 選擇一個或多個研究地區，逐時比較三項海洋變數。
- Plotly 互動折線圖，以及各地區平均值、最大值、標準差。
- 由當次 API 預報自動產生描述性比較摘要。
- 下載含 UTF-8 BOM 的 CSV，方便 Excel 開啟。
- 顯示 API 請求時間、資料來源、錯誤、缺值與研究限制。
- 不使用模擬資料填補 API 失敗或模型缺值。

## 本機安裝與執行（macOS）

建議 Python 3.11–3.13。於專案根目錄執行：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
streamlit run app.py
```

瀏覽器會開啟本機 Streamlit 頁面。停止服務按終端機的 `Control+C`。

## 測試

```bash
python -m unittest discover -s tests -v
```

單元測試使用模擬 HTTP 回應驗證請求參數、欄位轉換、缺值保留、錯誤格式和統計摘要；它不會連到線上 API。線上 API 冒煙測試可在可連網的環境執行：

```bash
python - <<'PY'
from ocean_data import fetch_location
data = fetch_location("基隆近海")
print(data.head())
print(data.notna().sum())
PY
```

## GitHub 與 Streamlit Community Cloud 部署

1. 在 GitHub 建立空白 repository。若要公開展示，選 Public；這會公開程式碼，先確認內容不含私人資料。
2. 在本資料夾初始化並推送。將 `git remote add origin` 後面的範例網址換成你建立的 repository 網址：

   ```bash
   git init
   git add .
   git commit -m "Build Taiwan Ocean Analytics MVP"
   git branch -M main
   git remote add origin https://github.com/你的帳號/你的專案名稱.git
   git push -u origin main
   ```

3. 登入 [Streamlit Community Cloud](https://share.streamlit.io/)；若首次使用，依頁面提示授權 GitHub。
4. 選 **Create app**，指定 repository、`main` branch、`app.py`，再按 **Deploy**。
5. 部署完成後用 Cloud URL 檢查三地資料、圖表及 CSV。推送後續 commit 會觸發更新。

以上步驟需要你自行登入並授權。此專案尚未推送 GitHub，也尚未公開部署。

### 白畫面或一直載入時

- `Uvicorn server started` 是 Streamlit 伺服器啟動時可能出現的日誌；本專案沒有直接使用 FastAPI 或自行啟動 Uvicorn。
- 首次載入會同時請求三個研究點，每個 API 請求逾時設為 12 秒；若 API 無法連線，頁面會在請求逾時後顯示錯誤，而不會無限等待。
- 到 Cloud 的 **Manage app → Logs** 查看是否有 Python 錯誤。若日誌顯示 server 正常啟動但瀏覽器仍一直載入，重新整理頁面或用無痕視窗檢查；這可能是瀏覽器與 Streamlit 伺服器之間的 WebSocket 連線問題，並不一定是 Python Traceback。

## 資料與研究限制

- API：[Open-Meteo Marine API](https://open-meteo.com/en/docs/marine-weather-api)。本應用請求 `wave_height`、`wave_period`、`sea_surface_temperature`，使用七日逐時預報和 `Asia/Taipei` 時區。
- 這些是數值模式預報，不是海上浮標或測站實測。不同模式來源、網格解析度和更新時間會影響數值。
- 三處座標是代表點，不代表整個沿岸；近岸地形、海流和天氣系統影響可能無法由單一網格完整呈現。
- 七日預報僅描述本次短期預報。不得由此直接推論長期氣候差異或因果關係。
- 欄位缺值會保持缺值；平均、最大值和標準差按各變數有效值計算。API 請求失敗會在頁面指出，不會產生假資料。

## 檔案

```text
app.py                                 Streamlit 網站
ocean_data.py                          API、資料整理、統計與摘要
requirements.txt                       Python 套件
tests/test_ocean_data.py               離線單元測試
docs/executive_summary.pdf             一頁 A4 Executive Summary
docs/presentation_script_zh-TW.md       三分鐘繁體中文展示講稿
```

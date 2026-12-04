# Video Library 影片架構庫

這是一個公開的影片骨架圖書館。只收「怎麼講」：開頭、中段骨架、結尾、風格。不放題材點子，也不決定最後要輸出成什麼格式。

## 資料夾

- hooks/ 開頭
- structures/ 中段骨架
- endings/ 結尾與金句
- styles/ 風格

## 標籤

類型（最多 2 個，或「通用」）：教人做、解釋為什麼、說故事、分享想法、整理別人的內容

長短：短（90 秒內）、中（1–5 分鐘）、長（5 分鐘以上）

## 給人看的網頁

挑骨架網頁在 docs/，用 GitHub Pages 發布（來源：main 的 /docs）。

本機預覽：在 docs/ 開 `python3 -m http.server 8765`，瀏覽器打開 http://127.0.0.1:8765/

## 給 AI 的用法

請先讀網站上的 [AGENT.md](https://neilskilltree.github.io/video-structure-library/AGENT.md) 和 [cards.json](https://neilskilltree.github.io/video-structure-library/cards.json)。入口索引是 [llms.txt](https://neilskilltree.github.io/video-structure-library/llms.txt)。

加卡後在倉庫根目錄執行：`python3 tools/build_index.py`，會更新 INDEX.md、docs/cards.json、docs/llms.txt、docs/AGENT.md。不要手改這些自動產生的檔。

sample/ 裡的檔只供本機預覽，不是正式館藏，也不會發布到網站。

CLAUDE.md — BuddhaSSD 專案工作流程
本文件供 Claude 在每次對話開始時讀取。

---
專案基本資訊

專案名稱：BuddhaSSD（Buddhist Semantic Shift Detection）
專案路徑：C:\buddhassd
研究者：LIUHSIENHUNG (NHU)
研究主題：佛典術語跨文本語義位移研究
關聯專案：BuddhaNLP（C:\buddha）

研究目標：
  建立適用於漢譯佛典的跨文本語義位移分析框架
  整合語境化嵌入、知識圖譜與 KWIC 驗證
  建立三分類判準：真語義位移／僅語境改變／技術性偽位移

---
與 BuddhaNLP 的關係

共用資源（唯讀引用，不修改）：
  C:\buddha\corpus_cache\     語料快取
  C:\buddha\cbeta_client.py   CBETA API 客戶端
  C:\buddha\buddhist_dict.txt 佛教術語詞典
  Neo4j 知識圖譜（bolt://localhost:7687）

獨立開發：
  usage corpus 建構
  語境化嵌入
  聚類分析
  三分類標註框架
  個案分析報告

---
環境設定

Python：3.12（Windows）
Shell：PowerShell
Neo4j：bolt://localhost:7687  /  neo4j  /  <YOUR_PASSWORD>
CBETA API：https://cbdata.dila.edu.tw/stable
GPU：NVIDIA GeForce RTX 4060 Laptop GPU（CUDA 12.1）

已安裝套件（繼承自 BuddhaNLP）：
neo4j==6.1.0
jieba==0.42.1
torch==2.5.1+cu121
pykeen==1.11.1
requests
pandas
scikit-learn    ← 新增，用於聚類分析
numpy
matplotlib

---
專案目錄結構

C:\buddhassd\
├── CLAUDE.md                    本文件
├── README.md                    專案說明
├── requirements.txt             依賴套件
├── .gitignore                   Git 排除清單
│
├── ── 核心腳本 ──────────────────────────────
├── build_usage_corpus.py        usage corpus 建構
├── embed_usage.py               語境化嵌入（基線版）
├── cluster_usage.py             聚類分析
├── kwic_verify.py               KWIC 驗證輔助
├── classify_shift.py            三分類標註介面
├── gen_term_report.py           個案分析報告生成
├── compare_budhanLP.py          與 BuddhaNLP 結果比較
│
├── ── 資料目錄 ──────────────────────────────
├── usage_corpus\                usage 語料庫
│   ├── 阿賴耶識_usage.jsonl
│   ├── 種子_usage.jsonl
│   ├── 習氣_usage.jsonl
│   ├── 依他起_usage.jsonl
│   └── 轉依_usage.jsonl
├── embeddings\                  嵌入向量
├── clusters\                    聚類結果
├── kwic_results\                KWIC 驗證記錄
├── reports\                     個案分析報告
│   ├── 阿賴耶識_report.md
│   ├── 種子_report.md
│   ├── 習氣_report.md
│   ├── 依他起_report.md
│   └── 轉依_report.md
└── corpus_cache\                本地語料快取（軟連結或複製）

---
五個核心術語

術語      T1579卷數  T1585  T1594  優先度
阿賴耶識  157筆      高頻   高頻   第一優先
種子      157筆      高頻   高頻   第一優先
習氣      11筆       中頻   高頻   第二優先
依他起    3筆(前30卷) 高頻  高頻   需補查卷51+
轉依      5筆(前30卷) 中頻  中頻   需補查卷51+

注意：依他起/轉依需查 T1579 卷51-80 攝抉擇分

---
三分類標準

1. 真語義位移
   概念功能、義理位置或解釋範圍產生穩定變化
   判準：clustering 分群 + KWIC 驗證 + 知識圖譜對照三者一致

2. 僅語境改變
   核心意義未變，論述重點或文本功能不同
   判準：clustering 有分群但 KWIC 顯示核心義涵一致

3. 技術性偽位移
   來自技術或資料問題：分詞錯誤、異名未合併、
   覆蓋不足、跨文本合併語境污染
   判準：KWIC 驗證發現異常，或 BuddhaNLP 已識別的雜訊類型

---
研究步驟

Phase 1：usage corpus 建構（當前）
  build_usage_corpus.py
  每術語從三部論典各抽取 100-200 筆含上下文用法

Phase 2：語境化嵌入
  embed_usage.py
  基線版：共現向量 + TF-IDF
  進階版：語境化嵌入（BERT 類）

Phase 3：聚類分析
  cluster_usage.py
  觀察術語 usage 是否形成可分辨群組

Phase 4：知識圖譜對照
  compare_buddhanlp.py
  比對 clustering 結果與 BuddhaNLP 圖譜關係

Phase 5：KWIC 驗證
  kwic_verify.py
  針對各術語聚類結果抽取代表性 usage 人工驗證

Phase 6：三分類標註
  classify_shift.py
  完成五個術語的三分類判讀

Phase 7：個案分析報告
  gen_term_report.py
  形成可納入論文的個案研究材料

---
重要注意事項

BuddhaNLP 語料唯讀 — 不修改 C:\buddha 任何檔案
Neo4j 共用 — 只查詢，不寫入新節點
cbeta_client.py — 從 C:\buddha 複製使用，不修改原檔
三分類標註 — 必須有 KWIC 文本依據，不能僅憑模型結果
依他起/轉依 — 需補查 T1579 卷51+，前30卷覆蓋不足
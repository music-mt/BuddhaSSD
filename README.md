# BuddhaSSD

**佛典術語的跨文本語義位移研究**
Buddhist Semantic Shift Detection

研究者：LIUHSIENHUNG (NHU)
關聯專案：[BuddhaNLP](https://github.com/music-mt/BuddhaNLP)

---

## 研究簡介

本研究建立一套適用於漢譯佛典的跨文本語義位移分析框架，
整合語境化嵌入、知識圖譜與 KWIC 驗證，
分析核心佛學術語在不同論典之間的語義差異與義理重構。

### Pilot Corpus

- 《瑜伽師地論》T1579
- 《成唯識論》T1585
- 《攝大乘論本》T1594

### 五個核心術語

阿賴耶識、種子、習氣、依他起、轉依

---

## 主要發現

| 術語 | 三分類判斷 | 關鍵證據 |
|------|----------|---------|
| 習氣 | 真語義位移 | T1579煩惱殘餘 vs T1585種子異名 |
| 轉依 | 真語義位移 | 三重位移：修行目標/十地證得/本體轉換 |
| 阿賴耶識 | 局部真語義位移 | 功能描述/解脫判準/所知依體 |
| 依他起 | 僅語境改變 | T1579↔T1594相似度0.8762 |
| 種子 | 語境差異為主 | 聚類高度混合，核心義涵穩定 |

---

## 研究流程

| Phase | 腳本 | 說明 |
|-------|------|------|
| 1 | build_usage_corpus.py | Usage Corpus 建構（940筆） |
| 2 | embed_usage.py | 語境化嵌入（共現向量） |
| 3 | cluster_usage.py | 聚類分析（K-means） |
| 4 | check_kg.py | 知識圖譜對照（BuddhaNLP Neo4j） |
| 5 | kwic_verify.py | KWIC 文本驗證 |
| 6 | gen_term_report.py | 個案分析報告生成 |

---

## 安裝
```bash
pip install neo4j jieba scikit-learn numpy pandas
```

## 執行
```bash
python build_usage_corpus.py
python embed_usage.py
python cluster_usage.py
python check_kg.py
python kwic_verify.py
python gen_term_report.py
```

---

## 與 BuddhaNLP 的關係

本研究以 BuddhaNLP 的知識圖譜（Neo4j）為對照基礎，
語料來自 BuddhaNLP 的 corpus_cache，
但分析框架與輸出完全獨立。

---

## 資料授權

語料來源：CBETA 數位典藏（2025R3）
程式碼授權：CC BY-NC 4.0
import os
import sys
sys.path.insert(0, "C:/buddha")
from neo4j import GraphDatabase

driver = GraphDatabase.driver("bolt://localhost:7687", auth=("neo4j", os.environ.get("NEO4J_PASS", "")))
terms  = ["阿賴耶識", "種子", "習氣", "依他起", "轉依"]

WORKS = {
    "T1579": "瑜伽師地論",
    "T1585": "成唯識論",
    "T1594": "攝大乘論本",
    "T0676": "解深密經",
}

print("=== 五術語在 BuddhaNLP 圖譜中的關係 ===")
for term in terms:
    print(f"\n── {term} ──")
    with driver.session() as s:
        rows = s.run("""
            MATCH (h:Term {name: $name})-[r]->(t:Term)
            RETURN type(r) AS rel, t.name AS target,
                   t.work AS tw, r.inferred AS inferred,
                   r.score AS score
            ORDER BY r.inferred, type(r)
            LIMIT 10
        """, name=term)
        found = False
        for row in rows:
            found = True
            tag   = "（推斷）" if row["inferred"] else ""
            tw    = WORKS.get(row["tw"], row["tw"] or "?")
            score = f"  score={row['score']:.4f}" if row["inferred"] else ""
            print(f"  -{row['rel']}-> {row['target']}（{tw}）{tag}{score}")
        if not found:
            print("  （無關係）")

        # 同時查詢被指向的關係
        rows2 = s.run("""
            MATCH (h:Term)-[r]->(t:Term {name: $name})
            WHERE r.inferred IS NULL
            RETURN type(r) AS rel, h.name AS source,
                   h.work AS hw
            LIMIT 5
        """, name=term)
        for row in rows2:
            hw = WORKS.get(row["hw"], row["hw"] or "?")
            print(f"  <-{row['rel']}-- {row['source']}（{hw}）")

driver.close()
print("\n✅ 完成")
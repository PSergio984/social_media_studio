"""
Publish history query — Decision from #5
GET /publish/history returns publish_attempts ordered by attemptAt desc
"""
from sqlalchemy import text

def get_history(session, *, variant_id: str | None = None, slot_id: str | None = None, platform: str | None = None, limit: int = 100):
    where = []
    params: dict = {}
    if variant_id:
        where.append("variantId = :variantId")
        params["variantId"] = variant_id
    if slot_id:
        where.append("slotId = :slotId")
        params["slotId"] = slot_id
    if platform:
        where.append("platform = :platform")
        params["platform"] = platform
    where_sql = f"WHERE {' AND '.join(where)}" if where else ""
    sql = f"SELECT id, idempotencyKey, slotId, variantId, platform, attemptAt, result, liveUrl, responseJson FROM publish_attempts {where_sql} ORDER BY attemptAt DESC LIMIT :limit"
    params["limit"] = limit
    rows = session.execute(text(sql), params).fetchall()
    return [
        {
            "id": r[0],
            "idempotencyKey": r[1],
            "slotId": r[2],
            "variantId": r[3],
            "platform": r[4],
            "attemptAt": r[5],
            "result": r[6],
            "liveUrl": r[7],
            "responseJson": r[8],
        }
        for r in rows
    ]

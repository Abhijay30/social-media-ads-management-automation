"""Insert a scheduled-in-the-future test draft for the dedicated browser test tenant."""

import sys
from datetime import timedelta

from backend import core


if __name__=="__main__":
    bid = int(sys.argv[1])
    email = sys.argv[2]
    if not email.startswith("browser-") or not email.endswith("@example.test"):
        raise SystemExit("The browser fixture requires a dedicated test account.")
    with core.db() as conn:
        valid = conn.execute(
            """SELECT 1 FROM members m JOIN users u ON u.id=m.user_id JOIN businesses b ON b.id=m.business_id
               WHERE b.id=%s AND u.email=%s AND b.name='Browser Academy' AND m.role='owner'""",(bid,email)
        ).fetchone()
        if not valid:
            raise SystemExit("The test business could not be verified.")
        account = conn.execute(
            """INSERT INTO accounts(business_id,platform,label,external_id,token,is_default)
               VALUES (%s,'linkedin','Browser fixture profile','browser-test',NULL,true) RETURNING id""",(bid,)
        ).fetchone()["id"]
        conn.execute(
            """INSERT INTO posts(business_id,platform,topic,category,caption,account_id,scheduled_at)
               VALUES (%s,'linkedin','Python course practice','Tips and tutorials','Start with a small project.',%s,%s)""",
            (bid,account,core.utcnow()+timedelta(minutes=25))
        )

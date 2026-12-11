import hashlib
from datetime import datetime, timedelta, timezone
from database import get_connection, init_db


def _hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat()


def seed() -> None:
    init_db()
    conn = get_connection()
    try:
        now = datetime.now(timezone.utc)

        demo_users = [
            ("admin_demo", _hash_password("Admin123!"), "admin", 1, _iso(now - timedelta(days=10))),
            ("agent_selin", _hash_password("Agent123!"), "agent", 1, _iso(now - timedelta(days=9))),
            ("agent_yagmur", _hash_password("Agent123!"), "agent", 1, _iso(now - timedelta(days=8))),
            ("user_nisa", _hash_password("User123!"), "requester", 1, _iso(now - timedelta(days=7))),
            ("user_furkan", _hash_password("User123!"), "requester", 1, _iso(now - timedelta(days=6))),
        ]

        for username, pw_hash, role, is_active, created_at in demo_users:
            conn.execute(
                """
                INSERT OR IGNORE INTO users (username, password_hash, role, is_active, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (username, pw_hash, role, is_active, created_at),
            )

        user_rows = conn.execute("SELECT id, username FROM users").fetchall()
        user_map = {row["username"]: row["id"] for row in user_rows}

        admin_id = user_map["admin_demo"]
        agent1_id = user_map["agent_selin"]
        agent2_id = user_map["agent_yagmur"]
        req1_id = user_map["user_nisa"]
        req2_id = user_map["user_furkan"]

        existing_titles = {
            row["title"] for row in conn.execute("SELECT title FROM tickets").fetchall()
        }

        t1_created = now - timedelta(hours=52)
        t1_resp = t1_created + timedelta(minutes=25)
        t1_closed = t1_created + timedelta(hours=4)

        t2_created = now - timedelta(hours=30)
        t2_resp = t2_created + timedelta(minutes=40)

        t3_created = now - timedelta(hours=12)

        t4_created = now - timedelta(days=3)
        t4_resp = t4_created + timedelta(minutes=15)
        t4_closed = t4_created + timedelta(hours=2)

        t5_created = now - timedelta(hours=3)

        demo_tickets = [
            (
                "[Seed] VPN baglantisi sik sik kopuyor",
                "Uzaktan calisirken kurumsal VPN baglantisi 10 dakikada bir dusuyor.",
                "network",
                "high",
                "closed",
                req1_id,
                agent1_id,
                _iso(t1_created),
                _iso(t1_closed),
                _iso(t1_resp),
                _iso(t1_closed),
            ),
            (
                "[Seed] Raporlama ekraninda zaman asimi hatasi",
                "Buyuk veri setlerinde aylik ozet raporu alinirken sayfa zaman asimina ugruyor.",
                "software",
                "medium",
                "in_progress",
                req2_id,
                agent2_id,
                _iso(t2_created),
                _iso(t2_resp),
                _iso(t2_resp),
                None,
            ),
            (
                "[Seed] Yeni personel hesap aktivasyonu",
                "Kurumsal e-posta ve portal hesabi henuz aktif edilmedi.",
                "account",
                "low",
                "open",
                req1_id,
                None,
                _iso(t3_created),
                _iso(t3_created),
                None,
                None,
            ),
            (
                "[Seed] Ana sunucu disk alani kritik seviyede",
                "Veritabani sunucusunda bos alan %5'in altina dustu, veri kaybi riski var.",
                "hardware",
                "critical",
                "closed",
                admin_id,
                agent1_id,
                _iso(t4_created),
                _iso(t4_closed),
                _iso(t4_resp),
                _iso(t4_closed),
            ),
            (
                "[Seed] Yazici kuyrugu takili kaldi",
                "3. kattaki ag yazicisina gonderilen isler beklemeye alindi.",
                "other",
                "low",
                "open",
                req2_id,
                agent2_id,
                _iso(t5_created),
                _iso(t5_created),
                None,
                None,
            ),
        ]

        inserted_tickets = 0
        for ticket in demo_tickets:
            title = ticket[0]
            if title not in existing_titles:
                conn.execute(
                    """
                    INSERT INTO tickets (
                        title, description, category, priority, status,
                        created_by, assigned_to, created_at, updated_at,
                        first_response_at, closed_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    ticket,
                )
                inserted_tickets += 1

        conn.commit()
        total_users = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"]
        total_tickets = conn.execute("SELECT COUNT(*) AS cnt FROM tickets").fetchone()["cnt"]
        print(f"Seed tamamlandi. Yeni eklenen ticket: {inserted_tickets} | Toplam user: {total_users}, toplam ticket: {total_tickets}")
    finally:
        conn.close()


if __name__ == "__main__":
    seed()

import json
import os
import shutil
import sqlite3
from datetime import datetime, timezone
from urllib import parse, request

DB_FILENAME = 'artists.db'
IMAGE_DIR = 'art_images'
# MET_BASE = 'https://collectionapi.metmuseum.org/public/collection/v1'

# 改成：
MET_BASE = 'https://api.artic.edu/api/v1'
IIIF_BASE = 'https://www.artic.edu/iiif/2'
HEADERS = {'User-Agent': 'ArtCurator/1.0'}

def _load_env_file() -> None:
    """用纯标准库自动加载常见路径下的 .env 文件到环境变量中。"""
    candidates = [
        '.env',
        os.path.join('..', '.env'),
        r'C:\Users\vicky\Projects\agents\.env',
    ]
    for path in candidates:
        if os.path.isfile(path):
            with open(path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith('#') or '=' not in line:
                        continue
                    key, val = line.split('=', 1)
                    key = key.strip()
                    val = val.strip().strip('"').strip("'")
                    os.environ.setdefault(key, val)


def ensure_runtime_directories() -> None:
    os.makedirs(IMAGE_DIR, exist_ok=True)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def slugify_name(name: str) -> str:
    cleaned = ''.join(ch.lower() if ch.isalnum() else '_' for ch in (name or '').strip())
    while '__' in cleaned:
        cleaned = cleaned.replace('__', '_')
    return cleaned.strip('_') or 'artist'


def sanitize_filename(name: str) -> str:
    cleaned = ''.join(ch if ch.isalnum() or ch in ('-', '_', '.') else '_' for ch in (name or '').strip())
    while '__' in cleaned:
        cleaned = cleaned.replace('__', '_')
    return cleaned.strip('._') or 'file'


def download_file(url: str, dest_path: str) -> str:
    ensure_runtime_directories()
    req = request.Request(url, headers=HEADERS)
    with request.urlopen(req, timeout=20) as response, open(dest_path, 'wb') as out:
        shutil.copyfileobj(response, out)
    return dest_path


def copy_image_to_library(src_path: str, artist_name: str, title: str) -> str:
    ensure_runtime_directories()
    if not src_path or not os.path.isfile(src_path):
        raise FileNotFoundError('Image file not found.')
    ext = os.path.splitext(src_path)[1].lower() or '.jpg'
    filename = f"{slugify_name(artist_name)}__{sanitize_filename(title)}__{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}{ext}"
    dest_path = os.path.join(IMAGE_DIR, filename)
    shutil.copy2(src_path, dest_path)
    return dest_path


def format_biography_md(artist_name: str, era: str, notes: str) -> str:
    era_text = era or 'Unknown'
    notes = (notes or '').strip()
    parts = [f'## {artist_name}', f'**Era:** {era_text}']
    parts.append(notes if notes else 'No biography information was available yet.')
    return '\n\n'.join(parts)


def format_gallery_caption(title: str, year: str, analysis: str) -> str:
    bits = [title or 'Untitled']
    if year:
        bits[0] += f' ({year})'
    if analysis:
        bits.append(analysis)
    return ' - '.join(bits)


def build_artist_dropdown_choices(db: 'ArtCuratorDB') -> list[tuple[str, str]]:
    return [(artist['name'], str(artist['id'])) for artist in db.get_all_artists()]


def build_gallery_items(artworks: list[dict]) -> list[tuple[str, str]]:
    return [(art['image_path'], format_gallery_caption(art['title'], art.get('year', ''), art.get('analysis', ''))) for art in artworks if art.get('image_path') and os.path.exists(art['image_path'])]

def delete_artist(self, artist_id: int) -> bool:
    artworks = self.get_artworks_for_artist(int(artist_id))
    with self._connect() as conn:
        conn.execute('PRAGMA foreign_keys = ON')
        cur = conn.execute('DELETE FROM artists WHERE id = ?', (int(artist_id),))
        conn.commit()
        deleted = cur.rowcount > 0
    if deleted:
        for art in artworks:
            path = art.get('image_path')
            if path and os.path.isfile(path):
                try:
                    os.remove(path)
                except OSError:
                    pass
    return deleted

def generate_chinese_biography_with_llm(artist_name: str, works_hint: str = "") -> str | None:
    """使用环境变量中的 OPENAI_API_KEY 调用 LLM，生成中文艺术家生平故事。"""
    _load_env_file()

    api_key = os.environ.get("GROQ_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("LLM ERROR: OPENAI_API_KEY not found in env")
        return None

    if os.environ.get("GROQ_API_KEY"):
        url = "https://api.groq.com/openai/v1/chat/completions"
        model = "qwen/qwen3.8-27b"
    else:
        url = "https://api.openai.com/v1/chat/completions"
        model = "gpt-4o-mini"


    #url = "https://api.openai.com/v1/chat/completions"
    prompt = (
        f"请用温暖、生动且有专业深度的中文，为艺术爱好者介绍艺术家「{artist_name}」，输出 Markdown 格式，包含以下 3 个部分：\n\n"
        "### 1. 一句话定位\n"
        "点明时代、国籍、核心艺术流派及历史地位。\n\n"
        "### 2. 生平故事\n"
        "300~450字，讲清人生关键转折点与艺术风格演变。\n\n"
        "### 3. 经典代表作深度赏析\n"
        "请从你最熟悉且公认最经典的作品中（如果有提供馆藏参考列表，优先从列表里挑一幅）**精选 1 幅代表作**，写清作品名称与创作年份，然后像博物馆金牌讲解员一样，带读者逐层看懂这幅画：\n"
        "- **第一眼看什么（构图与视觉中心）：** 视线被引导到哪里，画面结构有何巧思？\n"
        "- **细节与技法（色彩、光影与笔触）：** 艺术家用了什么标志性的用色、明暗对比或笔法？\n"
        "- **背后的情绪与故事：** 这幅画诞生于他人生的什么阶段，想传达什么感受？\n"
    )
    if works_hint:
        prompt += f"\n（参考：本次从博物馆拉取到的作品有：\n{works_hint}\n）\n"

    payload = {
        "model": model,  # 你也可以换成自己账号常用的模型，如 gpt-5.4-mini
        "messages": [
            {"role": "system", "content": "你是一位擅长用通俗、优雅的中文讲艺术史的博物馆策展人。"},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.7,
    }

    req = request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "ArtCurator/1.0",
        },
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
            return result["choices"][0]["message"]["content"].strip()
    except Exception as e:
        if hasattr(e, "read"):
            print("LLM ERROR:", repr(e), e.read().decode("utf-8", errors="replace"))
        else:
            print("LLM ERROR:", repr(e))
        return None




class ArtCuratorDB:
    def __init__(self, db_path: str = DB_FILENAME) -> None:
        self.db_path = db_path
        self.initialize()

    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def initialize(self) -> None:
        ensure_runtime_directories()
        with self._connect() as conn:
            conn.execute('PRAGMA foreign_keys = ON')
            conn.execute('CREATE TABLE IF NOT EXISTS artists (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE, era TEXT, biography_md TEXT, created_at TEXT NOT NULL)')
            conn.execute('CREATE TABLE IF NOT EXISTS artworks (id INTEGER PRIMARY KEY AUTOINCREMENT, artist_id INTEGER NOT NULL, title TEXT NOT NULL, year TEXT, analysis TEXT, image_path TEXT NOT NULL, source TEXT, created_at TEXT NOT NULL, FOREIGN KEY(artist_id) REFERENCES artists(id) ON DELETE CASCADE)')
            conn.commit()

    def _row_to_artist(self, row):
        return dict(row) if row else None

    def _row_to_artwork(self, row):
        return dict(row) if row else None

    def get_all_artists(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute('SELECT * FROM artists ORDER BY name COLLATE NOCASE').fetchall()
        return [self._row_to_artist(r) for r in rows]

    def get_artist_by_name(self, name: str) -> dict | None:
        with self._connect() as conn:
            row = conn.execute('SELECT * FROM artists WHERE name = ?', (name.strip(),)).fetchone()
        return self._row_to_artist(row)

    def get_artist_by_id(self, artist_id: int) -> dict | None:
        with self._connect() as conn:
            row = conn.execute('SELECT * FROM artists WHERE id = ?', (int(artist_id),)).fetchone()
        return self._row_to_artist(row)

    def upsert_artist(self, name: str, era: str, biography_md: str) -> dict:
        existing = self.get_artist_by_name(name)
        now = utc_now_iso()
        with self._connect() as conn:
            if existing:
                conn.execute('UPDATE artists SET era = ?, biography_md = ? WHERE id = ?', (era, biography_md, existing['id']))
                conn.commit()
                return self.get_artist_by_id(existing['id'])
            cur = conn.execute('INSERT INTO artists (name, era, biography_md, created_at) VALUES (?, ?, ?, ?)', (name.strip(), era, biography_md, now))
            conn.commit()
            return self.get_artist_by_id(cur.lastrowid)

    def get_artworks_for_artist(self, artist_id: int) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute('SELECT * FROM artworks WHERE artist_id = ? ORDER BY id ASC', (int(artist_id),)).fetchall()
        return [self._row_to_artwork(r) for r in rows]

    def add_artwork(self, artist_id: int, title: str, year: str, analysis: str, image_path: str, source: str) -> dict:
        now = utc_now_iso()
        with self._connect() as conn:
            cur = conn.execute('INSERT INTO artworks (artist_id, title, year, analysis, image_path, source, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)', (int(artist_id), title.strip(), year.strip(), analysis.strip(), image_path, source, now))
            conn.commit()
            row = conn.execute('SELECT * FROM artworks WHERE id = ?', (cur.lastrowid,)).fetchone()
        return self._row_to_artwork(row)

    def artist_exists(self, name: str) -> bool:
        return self.get_artist_by_name(name) is not None
    
    def delete_artist(self, artist_id: int) -> bool:
        artworks = self.get_artworks_for_artist(int(artist_id))
        with self._connect() as conn:
            conn.execute('PRAGMA foreign_keys = ON')
            cur = conn.execute('DELETE FROM artists WHERE id = ?', (int(artist_id),))
            conn.commit()
            deleted = cur.rowcount > 0
        if deleted:
            for art in artworks:
                path = art.get('image_path')
                if path and os.path.isfile(path):
                    try:
                        os.remove(path)
                    except OSError:
                        pass
        return deleted



class MetMuseumClient:
    def __init__(self) -> None:
        pass

    def _get_json(self, url: str) -> dict | None:
        try:
            req = request.Request(url, headers=HEADERS)
            with request.urlopen(req, timeout=20) as response:
                payload = response.read().decode('utf-8', errors='replace')
            return json.loads(payload)
        except Exception:
            return None

    def _search_artworks(self, artist_name: str, limit: int = 8) -> list[dict]:
        query = parse.urlencode({
            'q': artist_name,
            'fields': 'id,title,artist_display,date_display,image_id,medium_display',
            'limit': limit,
        })
        data = self._get_json(f'{MET_BASE}/artworks/search?{query}') or {}
        items = data.get('data') or []
        return items if isinstance(items, list) else []

    def search_artist_object_ids(self, artist_name: str) -> list[int]:
        return [int(item['id']) for item in self._search_artworks(artist_name, limit=8) if item.get('id')]

    def fetch_object(self, object_id: int) -> dict | None:
        data = self._get_json(
            f'{MET_BASE}/artworks/{int(object_id)}?fields=id,title,artist_display,date_display,image_id,medium_display'
        )
        if not data or not data.get('data'):
            return None
        obj = data['data']
        return obj if obj.get('image_id') else None

    def _is_matching_artist(self, search_name: str, artist_display: str) -> bool:
        """要求搜索词中的所有有效关键词（如 'han' 和 'gan'）都出现在作者信息中。"""
        if not artist_display:
            return False
        display_lower = artist_display.lower()
        tokens = [t for t in search_name.lower().split() if len(t) >= 3]
        return all(t in display_lower for t in tokens) if tokens else True

    def fetch_artist_profile(self, artist_name: str) -> tuple[str, str]:
        items = self._search_artworks(artist_name, limit=5)
        era = 'Unknown'
        notes = []
        for obj in items:
            if not self._is_matching_artist(artist_name, obj.get('artist_display', '')):
                continue
            if era == 'Unknown' and obj.get('artist_display'):
                era = obj['artist_display'].replace('\n', ' ').strip()
            title = obj.get('title') or 'Untitled'
            year = obj.get('date_display') or ''
            notes.append(f'- {title} - {year}' if year else f'- {title}')
        works_hint = "\n".join(notes) if notes else ""
        # 优先用 LLM 生成中文生平故事
        zh_bio = generate_chinese_biography_with_llm(artist_name, works_hint)
        if zh_bio:
            return era, zh_bio

        # 如果没配置 API Key 或网络失败，再走原来的兜底
        if notes:
            bio = f"已从博物馆公开数据中找到 **{artist_name}** 的部分代表作：\n\n" + works_hint
        else:
            bio = f"暂未找到 **{artist_name}** 的公开馆藏资料，你仍可以手动添加中文笔记和作品图片。"
        return era, bio


    def _fetch_from_artic(self, artist_name: str, limit: int) -> list[dict]:
        """第 1 站：芝加哥艺术学院 (Art Institute of Chicago)"""
        artworks = []
        for obj in self._search_artworks(artist_name, limit=limit):
            image_id = obj.get('image_id')
            if not image_id:
                continue
            image_url = f'{IIIF_BASE}/{image_id}/full/843,/0/default.jpg'
            title = obj.get('title') or 'Untitled'
            year = obj.get('date_display') or ''
            analysis = obj.get('medium_display') or ''
            object_id = obj.get('id')
            filename = f"{slugify_name(artist_name)}__artic__{sanitize_filename(title)}__{object_id}.jpg"
            dest_path = os.path.join(IMAGE_DIR, filename)
            try:
                download_file(image_url, dest_path)
            except Exception:
                continue
            artworks.append({
                'artist_name': artist_name,
                'title': title,
                'year': year,
                'analysis': analysis,
                'image_path': dest_path,
                'source': 'artic',
            })
        return artworks

    def _fetch_from_cleveland(self, artist_name: str, limit: int) -> list[dict]:
        """第 2 站：克利夫兰艺术博物馆 (Cleveland Museum of Art)"""
        artworks = []
        query = parse.urlencode({'q': artist_name, 'has_image': 1, 'limit': limit})
        data = self._get_json(f'https://openaccess-api.clevelandart.org/api/artworks/?{query}') or {}
        for obj in data.get('data') or []:
            web_img = (obj.get('images') or {}).get('web') or {}
            image_url = web_img.get('url')
            if not image_url:
                continue
            title = obj.get('title') or 'Untitled'
            year = obj.get('creation_date') or ''
            analysis = obj.get('technique') or obj.get('department') or ''
            object_id = obj.get('id')
            filename = f"{slugify_name(artist_name)}__cma__{sanitize_filename(title)}__{object_id}.jpg"
            dest_path = os.path.join(IMAGE_DIR, filename)
            try:
                download_file(image_url, dest_path)
            except Exception:
                continue
            artworks.append({
                'artist_name': artist_name,
                'title': title,
                'year': year,
                'analysis': analysis,
                'image_path': dest_path,
                'source': 'cleveland',
            })
        return artworks

    def _fetch_from_wikimedia(self, artist_name: str, limit: int) -> list[dict]:
        """第 3 站：维基共享资源 (Wikimedia Commons)"""
        artworks = []
        query = parse.urlencode({
            'action': 'query',
            'generator': 'search',
            'gsrsearch': f'{artist_name} painting',
            'gsrnamespace': 6,
            'gsrlimit': limit * 2,
            'prop': 'imageinfo',
            'iiprop': 'url|mime',
            'iiurlwidth': 800,
            'format': 'json',
        })
        data = self._get_json(f'https://commons.wikimedia.org/w/api.php?{query}') or {}
        pages = ((data.get('query') or {}).get('pages') or {}).values()
        for page in pages:
            if len(artworks) >= limit:
                break
            info_list = page.get('imageinfo') or []
            if not info_list:
                continue
            info = info_list[0]
            mime = info.get('mime', '')
            if not mime.startswith('image/'):
                continue
            image_url = info.get('thumburl') or info.get('url')
            if not image_url:
                continue
            raw_title = (page.get('title') or 'Untitled').replace('File:', '')
            title = os.path.splitext(raw_title)[0][:80]
            page_id = page.get('pageid')
            filename = f"{slugify_name(artist_name)}__wiki__{sanitize_filename(title)}__{page_id}.jpg"
            dest_path = os.path.join(IMAGE_DIR, filename)
            try:
                download_file(image_url, dest_path)
            except Exception:
                continue
            artworks.append({
                'artist_name': artist_name,
                'title': title,
                'year': '',
                'analysis': 'Source: Wikimedia Commons',
                'image_path': dest_path,
                'source': 'wikimedia',
            })
        return artworks

    def fetch_public_domain_artworks(self, artist_name: str, max_items: int = 8) -> list[dict]:
        """按 AIC -> Cleveland -> Wikimedia 顺序轮流查，凑够 max_items 张即停"""
        results = []
        seen_titles = set()
        providers = [
            self._fetch_from_artic,
            self._fetch_from_cleveland,
            self._fetch_from_wikimedia,
        ]
        for fetcher in providers:
            remaining = max_items - len(results)
            if remaining <= 0:
                break
            try:
                batch = fetcher(artist_name, remaining)
            except Exception:
                batch = []
            for art in batch:
                key = (art.get('title') or '').strip().lower()
                if key and key in seen_titles:
                    continue
                seen_titles.add(key)
                results.append(art)
                if len(results) >= max_items:
                    break
        return results



def load_or_create_artist(db: ArtCuratorDB, met: MetMuseumClient, artist_name: str) -> tuple[dict, list[dict]]:
    artist_name = (artist_name or '').strip()
    if not artist_name:
        raise ValueError('Artist name is required.')
    existing = db.get_artist_by_name(artist_name)
    if existing:
        return existing, db.get_artworks_for_artist(existing['id'])
    try:
        era, bio_notes = met.fetch_artist_profile(artist_name)
    except Exception:
        era, bio_notes = 'Unknown', f'Limited public-domain museum data was found for **{artist_name}**.'
    artist = db.upsert_artist(artist_name, era, format_biography_md(artist_name, era, bio_notes))
    artworks = []
    try:
        artworks = met.fetch_public_domain_artworks(artist_name)
    except Exception:
        artworks = []
    for art in artworks:
        db.add_artwork(artist['id'], art['title'], art.get('year', ''), art.get('analysis', ''), art['image_path'], art.get('source', 'met'))
    return db.get_artist_by_id(artist['id']), db.get_artworks_for_artist(artist['id'])


def save_manual_artwork(db: ArtCuratorDB, artist_id: int, title: str, year: str, analysis: str, image_filepath: str) -> dict:
    artist = db.get_artist_by_id(int(artist_id))
    if not artist:
        raise ValueError('Artist not found.')
    saved_path = copy_image_to_library(image_filepath, artist['name'], title)
    return db.add_artwork(artist['id'], title, year, analysis, saved_path, 'manual_upload')


def get_artist_view_model(db: ArtCuratorDB, artist_id: int) -> dict:
    artist = db.get_artist_by_id(int(artist_id))
    artworks = db.get_artworks_for_artist(int(artist_id))
    return {'artist': artist, 'gallery_items': build_gallery_items(artworks), 'artworks_count': len(artworks), 'empty_state_md': 'No artworks are stored for this artist yet. Use **Add / Upload Artwork** to add one.'}

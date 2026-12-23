# Art Curator Web App — Detailed Engineering Design

## 1) Goal

Build a local, personal **Art Curator** web application in a single sandbox directory using:

- **Backend:** Python standard library only
- **Database:** local SQLite file `artists.db`
- **Image storage:** local folder `art_images/`
- **UI:** Gradio 6

The app must let a user:

1. Create or load an artist profile from SQLite
2. Persist artist biography/era and artworks locally
3. Fetch public-domain artworks from The Met Museum API using `urllib.request`
4. Manually upload artwork images and metadata
5. Browse saved artists immediately via dropdown without refetching
6. Show a polished, human-readable UI with **no raw JSON/dicts shown**

---

## 2) Constraints and Implementation Rules

### Backend constraints
Use only these standard library modules:

- `sqlite3`
- `urllib.request`
- `json`
- `os`
- `shutil`
- `datetime`

No external backend packages.

### Frontend constraints
- Use **Gradio 6**
- Use only Gradio + Python standard library
- Must use:
  - `gr.Tabs`
  - `gr.Markdown`
  - `gr.Gallery`
  - `gr.Dropdown`
  - `gr.Image(type="filepath")`
  - `gr.State` where needed
- Do **not** use `gr.JSON`
- Do **not** dump raw dicts/lists into textboxes
- Keep all Python files in the same directory

### UI constraints
- Two tabs exactly:
  - **Artist Archive**
  - **Add / Upload Artwork**
- Artistic profile text should render as Markdown
- Gallery captions must show readable info like title/year/analysis
- The app should feel polished and immediately usable

---

## 3) Proposed File Layout

All files live in the same directory.

- `backend.py` — SQLite, fetch, save, load, image persistence, helper logic
- `app.py` — Gradio 6 UI and event wiring
- `test_backend.py` — unit tests for backend behavior

Runtime data folders created as needed:

- `artists.db`
- `art_images/`

---

## 4) Data Model and SQLite Schema

## Table: `artists`

Stores one row per artist.

### Columns
- `id` INTEGER PRIMARY KEY AUTOINCREMENT
- `name` TEXT NOT NULL UNIQUE
- `era` TEXT
- `biography_md` TEXT
- `created_at` TEXT NOT NULL

### Notes
- `name` must be unique to support instant reuse and avoid duplicate profiles
- `biography_md` should be markdown-ready text for clean display in Gradio
- `created_at` should be ISO 8601 UTC string

---

## Table: `artworks`

Stores one row per artwork linked to an artist.

### Columns
- `id` INTEGER PRIMARY KEY AUTOINCREMENT
- `artist_id` INTEGER NOT NULL
- `title` TEXT NOT NULL
- `year` TEXT
- `analysis` TEXT
- `image_path` TEXT NOT NULL
- `source` TEXT
- `created_at` TEXT NOT NULL

### Foreign key
- `artist_id` references `artists(id)`

### Notes
- `source` should distinguish origins like:
  - `"met"`
  - `"manual_upload"`
- `image_path` should store the local saved path, not a remote URL

---

## 5) Backend Design

## Module: `backend.py`

This module owns all persistence and data retrieval logic.

### Responsibilities
1. Initialize database schema
2. Insert/update/query artists
3. Insert/query artworks
4. Fetch artist metadata and museum artworks
5. Download and save artwork images locally
6. Provide clean data structures for the frontend

---

## 5.1 Backend Data Structures

Use lightweight returned dictionaries and lists internally between backend and frontend.

### Artist record shape
```python
{
    "id": int,
    "name": str,
    "era": str,
    "biography_md": str,
    "created_at": str
}
```

### Artwork record shape
```python
{
    "id": int,
    "artist_id": int,
    "title": str,
    "year": str,
    "analysis": str,
    "image_path": str,
    "source": str,
    "created_at": str
}
```

### Frontend-facing display shape
For gallery display, backend should return a list of tuples:
```python
[
    (image_path, caption),
    ...
]
```

Where `caption` is a readable string like:
- `"Starry Night (1889) — Post-impressionist landscape study"`

---

## 5.2 Backend Classes / Functions

No code implementation here—only the intended signatures and behavior.

### Class: `ArtCuratorDB`

Encapsulates all database operations.

#### Methods
```python
class ArtCuratorDB:
    def __init__(self, db_path: str = "artists.db") -> None: ...
    def initialize(self) -> None: ...
    def get_all_artists(self) -> list[dict]: ...
    def get_artist_by_name(self, name: str) -> dict | None: ...
    def get_artist_by_id(self, artist_id: int) -> dict | None: ...
    def upsert_artist(self, name: str, era: str, biography_md: str) -> dict: ...
    def get_artworks_for_artist(self, artist_id: int) -> list[dict]: ...
    def add_artwork(
        self,
        artist_id: int,
        title: str,
        year: str,
        analysis: str,
        image_path: str,
        source: str
    ) -> dict: ...
    def artist_exists(self, name: str) -> bool: ...
```

### Expected behavior
- `initialize()` creates tables if missing
- `get_all_artists()` returns artists sorted alphabetically
- `upsert_artist()` inserts new artist or updates existing biography/era if desired
- `get_artworks_for_artist()` returns artworks sorted newest-first or by creation order
- `add_artwork()` stores a single artwork row and returns it in dict form

---

### Class: `MetMuseumClient`

Handles public-domain lookup using `urllib.request`.

#### Methods
```python
class MetMuseumClient:
    def __init__(self) -> None: ...
    def search_artist_object_ids(self, artist_name: str) -> list[int]: ...
    def fetch_object(self, object_id: int) -> dict | None: ...
    def fetch_artist_profile(self, artist_name: str) -> tuple[str, str]: ...
    def fetch_public_domain_artworks(self, artist_name: str, max_items: int = 8) -> list[dict]: ...
```

### Expected behavior
- Use the Met search endpoint:
  - `/public/collection/v1/search`
- Then fetch each object via:
  - `/public/collection/v1/objects/{id}`
- Filter for public-domain or usable images where possible
- If an object lacks an image, skip it
- Build clean artwork dicts for saving locally

### Artist profile fetch strategy
The Met API is primarily object-focused, not artist biography-focused. So the backend should implement a conservative strategy:

1. Use artist name as the query term for available object search
2. Infer a simple era label when possible from returned objects or fallback text
3. Produce a safe, markdown-formatted biography summary using public information found in object records

If no useful public info is found:
- `era` should be `"Unknown"`
- biography markdown should explain that only limited public-domain museum data was found

---

### Helper functions

```python
def ensure_runtime_directories() -> None: ...
def utc_now_iso() -> str: ...
def slugify_name(name: str) -> str: ...
def sanitize_filename(name: str) -> str: ...
def copy_image_to_library(src_path: str, artist_name: str, title: str) -> str: ...
def download_file(url: str, dest_path: str) -> str: ...
def format_biography_md(artist_name: str, era: str, notes: str) -> str: ...
def format_gallery_caption(title: str, year: str, analysis: str) -> str: ...
def build_artist_dropdown_choices(db: ArtCuratorDB) -> list[tuple[str, str]]: ...
def build_gallery_items(artworks: list[dict]) -> list[tuple[str, str]]: ...
```

### Behavior notes
- `copy_image_to_library()` should create a deterministic local filename inside `art_images/`
- `download_file()` should use `urllib.request.urlopen` and `shutil.copyfileobj` or equivalent standard-library flow
- `build_artist_dropdown_choices()` should return Gradio-friendly label/value tuples

---

## 5.3 Backend Workflow Functions

These are the primary business-logic entry points that the UI should call.

### Load or create artist
```python
def load_or_create_artist(db: ArtCuratorDB, met: MetMuseumClient, artist_name: str) -> tuple[dict, list[dict]]:
    ...
```

### Expected behavior
- If artist already exists in SQLite:
  - return stored artist row
  - return stored artworks
- If artist does not exist:
  - fetch public information and artworks from The Met API
  - create artist row
  - save all usable artworks locally in `art_images/`
  - insert artworks into SQLite
  - return the created artist and artworks

---

### Save a manual artwork
```python
def save_manual_artwork(
    db: ArtCuratorDB,
    artist_id: int,
    title: str,
    year: str,
    analysis: str,
    image_filepath: str
) -> dict:
    ...
```

### Expected behavior
- Copy uploaded image into `art_images/`
- Insert artwork row with `source="manual_upload"`
- Return saved artwork dict

---

### Prepare display payload for the UI
```python
def get_artist_view_model(db: ArtCuratorDB, artist_id: int) -> dict:
    ...
```

### Expected behavior
Return a single object containing:
- artist fields
- biography markdown
- artwork gallery items
- readable status text if no artworks exist

Example shape:
```python
{
    "artist": {...},
    "gallery_items": [(path, caption), ...],
    "artworks_count": int,
    "empty_state_md": str
}
```

---

## 6) Frontend Design

## Module: `app.py`

This module builds the Gradio 6 interface and binds events to backend functions.

---

## 6.1 UI Structure

Use `gr.Blocks()` with a polished layout.

### Main structure
- Header markdown
- Top-level `gr.State` to store selected artist id / name
- `gr.Tabs()`
  - Tab 1: `Artist Archive`
  - Tab 2: `Add / Upload Artwork`

---

## 6.2 Gradio 6 API Guidance for the Frontend Engineer

These notes are critical because the frontend engineer will not have Context7.

### Key component usage
- `gr.Image(type="filepath")` should be used for uploads so the backend receives a file path string
- `gr.Gallery` should receive a list of `(image, caption)` items or compatible gallery-friendly list
- `gr.Dropdown` should use `choices=[(label, value), ...]` or simple lists depending on implementation, but for clarity and stable selection, use label/value pairs
- `gr.State` should hold the current artist id/name for synchronization across tabs
- `gr.Tabs` and `gr.TabItem` should wrap the two tabs
- `gr.Markdown` should be used for biography/era display, not Textbox

### Event handlers
- Use component event methods like `.change()` and `.click()`
- Event handlers should return values in the same order as the listed outputs
- For selections, Gradio 6 supports event data with `gr.EventData` when needed
- Use `select` only if you need gallery item selection behavior; otherwise dropdown `change` and buttons are sufficient

### Important display guidance
- Do not use `gr.JSON`
- Do not output raw dictionaries/lists directly to text components
- Always convert backend data into:
  - Markdown for descriptive text
  - Gallery items for images
  - Dropdown choices for artist selection

### Suggested Gradio component patterns
- `gr.Dropdown(label="Saved artists", interactive=True)`
- `gr.Button("Load Artist")`
- `gr.Textbox(label="Artist name")` for new artist input
- `gr.Markdown()` for era/biography
- `gr.Gallery(label="Artworks")`
- `gr.Image(type="filepath", label="Artwork image")`
- `gr.Textbox(label="Title")`
- `gr.Textbox(label="Year")`
- `gr.Textbox(label="Analysis notes", lines=4)`

### Return values and partial updates
Use standard Gradio component updates where necessary, but keep the design simple:
- reload dropdown choices after any save
- update selected artist state after loading or creating an artist
- refresh biography markdown and gallery after loading or saving

---

## 6.3 Tab 1 — Artist Archive

### Purpose
Let the user browse saved artists instantly and load their artwork archive.

### Components
1. Header markdown
2. Artist dropdown:
   - shows previously saved artists immediately
   - no fetch required for already saved entries
3. Text input for new artist name
4. Button to load or create new artist
5. Era display markdown
6. Biography display markdown
7. Artwork gallery
8. Empty-state markdown when no artworks exist

### Suggested component names
- `artist_dropdown`
- `new_artist_name`
- `load_artist_button`
- `artist_era_md`
- `artist_bio_md`
- `artworks_gallery`
- `archive_status_md`

### Behavior
- Selecting an artist in the dropdown updates profile display and gallery
- Typing a new name and clicking the button:
  - checks SQLite first
  - otherwise fetches from The Met
  - saves data
  - updates dropdown choices
  - updates `gr.State`

### The archive should feel immediate
If an artist exists locally:
- load from SQLite immediately
- do not re-query external API

---

## 6.4 Tab 2 — Add / Upload Artwork

### Purpose
Allow manual addition of artworks for any existing artist.

### Components
1. Artist dropdown populated from saved artists
2. `gr.Image(type="filepath")` upload field
3. Title textbox
4. Year textbox
5. Analysis textbox
6. Save button
7. Confirmation/status markdown

### Behavior
- User selects an existing artist
- User uploads image file and fills metadata
- Save button copies image to `art_images/`
- Inserts artwork record into SQLite
- Refreshes:
  - gallery on Tab 1 if current artist matches
  - artist dropdown if needed
  - status markdown with success confirmation

### Empty-state handling
If no artists exist yet:
- show a helpful markdown prompt telling the user to create an artist first

---

## 6.5 Recommended Event Wiring

### Startup
- `db.initialize()`
- load artist dropdown choices
- optionally load the first artist if any exist

### Tab 1 events
- Dropdown change:
  - load artist by id/name
  - update state
  - update era markdown
  - update biography markdown
  - update gallery
  - update empty-state markdown
- Load/Create button click:
  - call `load_or_create_artist(...)`
  - refresh dropdown choices
  - set state to current artist
  - refresh profile and gallery

### Tab 2 events
- Save button click:
  - validate artist selection
  - validate image filepath and title
  - call `save_manual_artwork(...)`
  - update status markdown
  - refresh related UI if current artist changed

---

## 7) Function Signatures Summary

## `backend.py`

```python
class ArtCuratorDB:
    def __init__(self, db_path: str = "artists.db") -> None: ...
    def initialize(self) -> None: ...
    def get_all_artists(self) -> list[dict]: ...
    def get_artist_by_name(self, name: str) -> dict | None: ...
    def get_artist_by_id(self, artist_id: int) -> dict | None: ...
    def upsert_artist(self, name: str, era: str, biography_md: str) -> dict: ...
    def get_artworks_for_artist(self, artist_id: int) -> list[dict]: ...
    def add_artwork(
        self,
        artist_id: int,
        title: str,
        year: str,
        analysis: str,
        image_path: str,
        source: str
    ) -> dict: ...
    def artist_exists(self, name: str) -> bool: ...

class MetMuseumClient:
    def __init__(self) -> None: ...
    def search_artist_object_ids(self, artist_name: str) -> list[int]: ...
    def fetch_object(self, object_id: int) -> dict | None: ...
    def fetch_artist_profile(self, artist_name: str) -> tuple[str, str]: ...
    def fetch_public_domain_artworks(self, artist_name: str, max_items: int = 8) -> list[dict]: ...

def ensure_runtime_directories() -> None: ...
def utc_now_iso() -> str: ...
def slugify_name(name: str) -> str: ...
def sanitize_filename(name: str) -> str: ...
def download_file(url: str, dest_path: str) -> str: ...
def copy_image_to_library(src_path: str, artist_name: str, title: str) -> str: ...
def format_biography_md(artist_name: str, era: str, notes: str) -> str: ...
def format_gallery_caption(title: str, year: str, analysis: str) -> str: ...
def build_artist_dropdown_choices(db: ArtCuratorDB) -> list[tuple[str, str]]: ...
def build_gallery_items(artworks: list[dict]) -> list[tuple[str, str]]: ...
def load_or_create_artist(db: ArtCuratorDB, met: MetMuseumClient, artist_name: str) -> tuple[dict, list[dict]]: ...
def save_manual_artwork(
    db: ArtCuratorDB,
    artist_id: int,
    title: str,
    year: str,
    analysis: str,
    image_filepath: str
) -> dict: ...
def get_artist_view_model(db: ArtCuratorDB, artist_id: int) -> dict: ...
```

---

## `app.py`

```python
def build_app() -> gr.Blocks: ...
def refresh_artist_ui(artist_id: int | None) -> tuple: ...
def on_artist_selected(selected_artist_id: int | str | None) -> tuple: ...
def on_load_or_create_artist(artist_name: str) -> tuple: ...
def on_save_manual_artwork(
    artist_id: int | str | None,
    image_filepath: str | None,
    title: str,
    year: str,
    analysis: str
) -> tuple: ...
def run() -> None: ...
```

### Notes
- `build_app()` constructs the Blocks UI
- `run()` calls launch
- The exact tuple contents returned by handlers should align with the chosen component outputs

---

## `test_backend.py`

Unit tests should target backend logic only.

### Suggested test functions
```python
def test_initialize_creates_tables(tmp_path): ...
def test_upsert_and_get_artist(tmp_path): ...
def test_add_and_fetch_artwork(tmp_path): ...
def test_build_artist_dropdown_choices(tmp_path): ...
def test_copy_image_to_library(tmp_path): ...
def test_load_or_create_artist_existing_artist_skips_fetch(tmp_path, monkeypatch=None): ...
```

If the sandbox does not provide pytest-style fixtures, use standard `unittest` patterns and temp directories.

---

## 8) Engineer Assignments

## backend_engineer

### Deliverables
Implement `backend.py`.

### Responsibilities
- Create SQLite schema
- Implement all database CRUD functions
- Implement Met API client using `urllib.request`
- Implement image persistence
- Implement load-or-create artist flow
- Ensure all data is local and robust
- Handle failures gracefully:
  - network failure should not break local browsing
  - missing artwork images should be skipped
  - missing biography data should fall back cleanly

### Acceptance criteria
- Database file created locally as `artists.db`
- Artist browsing works from local storage without external fetch once saved
- External API fetch only occurs when artist is not already stored
- Artwork images are saved to `art_images/`
- Returned data is compatible with the frontend

---

## frontend_engineer

### Deliverables
Implement `app.py`.

### Responsibilities
- Build polished Gradio 6 interface
- Use tabs exactly as required
- Populate and refresh artist dropdowns
- Show artist era and biography in Markdown
- Display artworks in `gr.Gallery`
- Provide manual upload form using `gr.Image(type="filepath")`
- Keep selected artist synchronized with `gr.State`
- Ensure no raw JSON appears in the UI

### Acceptance criteria
- UI loads successfully
- Existing artists are immediately browseable
- Creating/loading an artist updates dropdowns and displays
- Manual upload works and persists
- Interface is clean and human-readable

### Gradio 6 implementation guidance
- Prefer `Blocks`, `Tabs`, `TabItem`, `Markdown`, `Dropdown`, `Button`, `Image(type="filepath")`, `Gallery`, `State`
- Use `.click()` and `.change()` handlers
- Return component updates in the same order as outputs
- Keep all handlers simple and predictable

---

## test_engineer

### Deliverables
Implement `test_backend.py`.

### Responsibilities
- Write tests for schema initialization
- Verify artist CRUD behavior
- Verify artwork insertion and retrieval
- Verify image-copy logic
- Verify dropdown/gallery formatting helpers
- Verify load-or-create behavior for existing artists
- Mock or isolate network-dependent functions where needed

### Acceptance criteria
- Tests run locally in the sandbox
- Tests do not require internet access for core coverage
- Backend behavior is validated deterministically
- Tests cover edge cases like:
  - duplicate artist names
  - missing image file
  - empty artwork list
  - no network response

---

## 9) Error Handling and Edge Cases

### If artist already exists
- Load from SQLite immediately
- Do not call the Met API again

### If network fetch fails
- Create/load artist with empty or fallback biography
- Show a markdown message indicating limited external data
- Allow manual upload to continue functioning

### If Met object has no image
- Skip it
- Continue processing remaining objects

### If uploaded image path is invalid
- Return a user-friendly error status
- Do not create partial database records

### If artist has no artworks
- Show an empty-state markdown message instead of an empty or confusing gallery

---

## 10) UX Notes

The app should feel like a personal archive, not a debugging tool.

### Recommended UI wording
- “Saved artists”
- “Load or create artist”
- “Artist era”
- “Biography”
- “Artworks”
- “Add / Upload Artwork”
- “Upload an image to permanently add it to the archive”

### Recommended markdown formatting
For biography display:
- Artist name as heading
- Era in bold
- Bio text in paragraphs
- A short note when data is limited

Example display intent:
- `## Vincent van Gogh`
- `**Era:** Post-Impressionism`
- biography paragraph text below

---

## 11) Minimal Success Definition

The system is successful if:

1. The app launches
2. SQLite schema is created locally
3. Artists can be added and later reselected from a dropdown
4. Existing artists load from SQLite without refetching
5. The Met API is used for new artists when possible
6. Artwork images are saved locally in `art_images/`
7. Manual artwork upload works
8. The UI remains clean and human-readable
9. Tests validate backend behavior

---

## 12) Final Implementation Order

1. **backend_engineer**
   - Build `backend.py`
   - Confirm DB schema and helper behavior
   - Validate local save/load flow

2. **frontend_engineer**
   - Build `app.py`
   - Wire backend functions into Gradio 6 UI
   - Ensure smooth dropdown/gallery refresh behavior

3. **test_engineer**
   - Build `test_backend.py`
   - Cover database, file, and helper logic
   - Mock network-dependent behavior

---

## 13) Recommended Integration Contract

The frontend should depend on backend outputs only through these stable forms:

- artist dropdown choices: `list[tuple[str, str]]`
- biography markdown: `str`
- gallery data: `list[tuple[str, str]]`
- status messages: `str`
- selected artist state: `int | None`

This keeps the UI simple and prevents raw database records from leaking into the interface.

---

## 14) Deliverable Summary by Engineer

### backend_engineer
- `backend.py`
- SQLite schema
- Met API client
- file/image persistence
- all persistence/business logic

### frontend_engineer
- `app.py`
- Gradio 6 UI
- event wiring
- polished display and state sync

### test_engineer
- `test_backend.py`
- deterministic backend tests
- temp DB/image tests
- mocked fetch behavior


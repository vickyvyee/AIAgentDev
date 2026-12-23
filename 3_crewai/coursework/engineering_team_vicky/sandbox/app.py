import gradio as gr

from backend import (
    ArtCuratorDB,
    MetMuseumClient,
    build_artist_dropdown_choices,
    get_artist_view_model,
    load_or_create_artist,
    save_manual_artwork,
)


db = ArtCuratorDB()
met = MetMuseumClient()


def _state_value(artist_id):
    return str(artist_id) if artist_id else None


def _view_for_artist(artist_id):
    if not artist_id:
        return (
            "### Artist era\n\n_Select or create an artist to begin._",
            "### Biography\n\n_No artist profile loaded yet._",
            [],
            "Select or create an artist to begin.",
        )
    vm = get_artist_view_model(db, int(artist_id))
    artist = vm["artist"]
    if not artist:
        return (
            "### Artist era\n\n_Artist not found._",
            "### Biography\n\n_Artist not found._",
            [],
            "Artist not found.",
        )

    era = artist.get("era") or "Unknown"
    era_md = f"### Artist era\n\n**{era}**"
    bio_md = artist.get("biography_md") or f"## {artist['name']}\n\nNo biography information is available yet."
    gallery = vm["gallery_items"]
    empty_state = vm["empty_state_md"] if not gallery else ""
    return era_md, bio_md, gallery, empty_state


def refresh_artist_ui(artist_id):
    return _view_for_artist(artist_id)


def on_artist_selected(selected_artist_id):
    era_md, bio_md, gallery, status = _view_for_artist(selected_artist_id)
    return _state_value(selected_artist_id), era_md, bio_md, gallery, status


def on_load_or_create_artist(artist_name):
    artist_name = (artist_name or "").strip()
    choices = build_artist_dropdown_choices(db)
    if not artist_name:
        return (
            None,
            gr.update(choices=choices),
            gr.update(choices=choices),
            "### Artist era\n\n_Select or create an artist to begin._",
            "### Biography\n\n_Enter a name to load or create an artist._",
            [],
            "Enter an artist name first.",
        )

    artist, _ = load_or_create_artist(db, met, artist_name)
    choices = build_artist_dropdown_choices(db)
    era_md, bio_md, gallery, empty_state = _view_for_artist(artist["id"])
    status = empty_state or f"Loaded **{artist['name']}** successfully."
    return (
        str(artist["id"]),
        gr.update(choices=choices, value=str(artist["id"])),
        gr.update(choices=choices, value=str(artist["id"])),
        era_md,
        bio_md,
        gallery,
        status,
    )

def on_delete_artist(artist_id):
    if not artist_id:
        choices = build_artist_dropdown_choices(db)
        return (
            None,
            gr.update(choices=choices),
            gr.update(choices=choices),
            "### Artist era\n\n_Select or create an artist to begin._",
            "### Biography\n\n_No artist profile loaded yet._",
            [],
            "Please select an artist to delete.",
        )

    artist = db.get_artist_by_id(int(artist_id))
    artist_name = artist["name"] if artist else f"ID {artist_id}"
    db.delete_artist(int(artist_id))

    choices = build_artist_dropdown_choices(db)
    next_id = choices[0][1] if choices else None
    era_md, bio_md, gallery, empty_state = _view_for_artist(next_id)
    status = f"Deleted **{artist_name}**." + (f" {empty_state}" if empty_state else "")

    return (
        next_id,
        gr.update(choices=choices, value=next_id),
        gr.update(choices=choices, value=next_id),
        era_md,
        bio_md,
        gallery,
        status,
    )

def on_save_manual_artwork(artist_id, image_filepath, title, year, analysis):
    choices = build_artist_dropdown_choices(db)
    if not artist_id:
        return (
            None,
            gr.update(choices=choices),
            gr.update(choices=choices),
            "Please select an artist first.",
        )
    if not image_filepath:
        return (
            _state_value(artist_id),
            gr.update(choices=choices),
            gr.update(choices=choices),
            "Please upload an image file.",
        )

    title = (title or "").strip()
    if not title:
        return (
            _state_value(artist_id),
            gr.update(choices=choices),
            gr.update(choices=choices),
            "Please enter a title.",
        )

    save_manual_artwork(db, int(artist_id), title, year or "", analysis or "", image_filepath)
    choices = build_artist_dropdown_choices(db)
    return (
        _state_value(artist_id),
        gr.update(choices=choices, value=_state_value(artist_id)),
        gr.update(choices=choices, value=_state_value(artist_id)),
        f"Saved **{title}** to the archive.",
    )


def build_app():
    choices = build_artist_dropdown_choices(db)
    initial_value = choices[0][1] if choices else None
    initial_era_md, initial_bio_md, initial_gallery, initial_status = _view_for_artist(initial_value)

    with gr.Blocks(
        title="Art Curator",
        theme=gr.themes.Soft(
            primary_hue="blue",
            secondary_hue="violet",
            neutral_hue="gray",
        ).set(
            body_background_fill="#f5f7fb",
            body_background_fill_dark="#111827",
            block_background_fill="#ffffff",
            block_background_fill_dark="#1f2937",
            border_color_primary="#209dd7",
            button_primary_background_fill="#209dd7",
            button_primary_background_fill_hover="#1b87ba",
            button_primary_text_color="#ffffff",
            button_secondary_background_fill="#ecad0a",
            button_secondary_background_fill_hover="#d89800",
            button_secondary_text_color="#111827",
            link_text_color="#753991",
        ),
    ) as demo:
        gr.Markdown(
            "# Art Curator\n"
            "A private local archive for artists and artworks. Browse saved artists instantly, or add new profiles and artwork locally."
        )

        current_artist = gr.State(initial_value)

        with gr.Tabs():
            with gr.TabItem("Artist Archive"):
                with gr.Row():
                    artist_dropdown = gr.Dropdown(label="Saved artists", choices=choices, value=initial_value, interactive=True)
                    new_artist_name = gr.Textbox(label="Load or create artist", placeholder="Enter an artist name")
                    load_artist_button = gr.Button("Load Artist", variant="primary")
                    delete_artist_button = gr.Button("Delete Artist", variant="stop")
                artist_era_md = gr.Markdown(value=initial_era_md)
                artist_bio_md = gr.Markdown(value=initial_bio_md)
                archive_status_md = gr.Markdown(value=initial_status)
                artworks_gallery = gr.Gallery(label="Artworks", columns=3, height=420, value=initial_gallery)

            with gr.TabItem("Add / Upload Artwork"):
                upload_artist_dropdown = gr.Dropdown(label="Artist", choices=choices, value=initial_value, interactive=True)
                artwork_image = gr.Image(type="filepath", label="Artwork image")
                artwork_title = gr.Textbox(label="Title")
                artwork_year = gr.Textbox(label="Year")
                artwork_analysis = gr.Textbox(label="Analysis notes", lines=4)
                save_artwork_button = gr.Button("Save Artwork", variant="secondary")
                upload_status_md = gr.Markdown(value="Upload an image to permanently add it to the archive.")

        artist_dropdown.change(on_artist_selected, inputs=[artist_dropdown], outputs=[current_artist, artist_era_md, artist_bio_md, artworks_gallery, archive_status_md])
        upload_artist_dropdown.change(on_artist_selected, inputs=[upload_artist_dropdown], outputs=[current_artist, artist_era_md, artist_bio_md, artworks_gallery, archive_status_md])
        load_artist_button.click(on_load_or_create_artist, inputs=[new_artist_name], outputs=[current_artist, artist_dropdown, upload_artist_dropdown, artist_era_md, artist_bio_md, artworks_gallery, archive_status_md])
        save_artwork_button.click(on_save_manual_artwork, inputs=[upload_artist_dropdown, artwork_image, artwork_title, artwork_year, artwork_analysis], outputs=[current_artist, artist_dropdown, upload_artist_dropdown, upload_status_md])
        delete_artist_button.click(
            on_delete_artist,
            inputs=[artist_dropdown],
            outputs=[current_artist, artist_dropdown, upload_artist_dropdown, artist_era_md, artist_bio_md, artworks_gallery, archive_status_md],
        )
    return demo


def run():
    build_app().launch()


if __name__ == "__main__":
    run()

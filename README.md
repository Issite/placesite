# PlaceSite

PlaceSite is a Flask-based image composition app that lets authorized users submit images for inclusion in a public timeline-style collage. Each submission includes an image URL plus placement coordinates and optional dimensions, and the application stores the downloaded image file for later composition.

## Overview

The project has two main behaviors:

- Public viewing: visitors can view the latest composite image, which is generated from all submitted images in chronological order.
- Restricted posting: only registered users with valid API keys can submit new image entries.

This design keeps the public experience fast by rendering and saving a final composite image file that can be served quickly to visitors.

## Core Features

- POST endpoint for submitting image placement data
- API key-based authentication for authorized users
- Image downloading and persistent storage on disk
- Metadata storage in the database for each uploaded image
- Chronological composition of all images into a single final image
- Cached composite output for fast public rendering

## API Endpoint

### Admin API

Admin endpoints use the `X-Admin-Key` header and the `ADMIN_API_KEY`
application setting.

- `GET /admin/users` lists all users.
- `POST /admin/users` creates a user. The request body must include
	`username` and may include `api_key`. When `api_key` is omitted, the server
	generates one and returns it once in the response.
- `GET /admin/users/<id-or-username>` returns one user.
- `DELETE /admin/users/<id-or-username>` deletes one user.
- `GET /admin/users/<id-or-username>/key` returns the stored API key hash.
- `DELETE /admin/users/<id-or-username>/key` revokes the user's API key
	without deleting the user record.

### POST /images

Creates a new image entry and queues it for inclusion in the composite.

#### Request body

For JSON submissions:
- image_url: URL of the image to download
- xpos: horizontal position of the image in the composite
- ypos: vertical position of the image in the composite
- width: optional width override (relative or absolute depending on your implementation)
- height: optional height override (relative or absolute depending on your implementation)
- relative_width: optional relative width value
- relative_height: optional relative height value
- absolute_width: optional absolute width value
- absolute_height: optional absolute height value


For multipart form submissions:
- image: uploaded image file
- xpos: horizontal position of the image in the composite
- ypos: vertical position of the image in the composite
- width: optional width override (relative or absolute depending on your implementation)
- height: optional height override (relative or absolute depending on your implementation)
- relative_width: optional relative width value
- relative_height: optional relative height value
- absolute_width: optional absolute width value
- absolute_height: optional absolute height value

When a file is uploaded, the server stores the file bytes directly and records
the image source as an `upload://...` reference.

#### Authentication

Requests must include a valid API key associated with a user in the database.

#### Behavior

1. Validate the API key against an existing user record.
2. Download the image from the provided URL.
3. Save the image file to storage.
4. Record the image metadata and file path in the database.
5. Allow the image to be included in future composite renders.

## Data Model

The app typically uses two related data stores:

- Users table: stores user accounts and API keys
- Images table: stores image metadata, placement values, file path, and timestamp

The image file itself is stored on disk, while the database tracks the reference and associated placement details.

## Public Composite View

When the public page is visited, the application:

1. Loads all stored images in chronological order.
2. Composites them onto a single output image.
3. Saves the result to a file.
4. Serves the cached composite to visitors.

This approach avoids recomputing the full composition on every request.

## Running locally

Create and activate a virtual environment, install dependencies, then run the app:

```bash
# optional: create venv
python -m venv .venv
source .venv/bin/activate

# install dependencies (use your preferred method)
pip install -e .

# set up configuration (copy from example)
cp .env.example .env

# run the application
python main.py
```

The `.env` file is untracked and contains local configuration like `FLASK_DEBUG`, `PORT`, `ADMIN_API_KEY`, and database settings. See `.env.example` for available variables.

Run tests with:

```bash
python -m pytest
```

## Standalone submit script

You can either upload a local image file or post an image URL without
installing any extra packages by using the included stdlib script:

```bash
python post_image.py ./example.png --xpos 0 --ypos 0
```

The script reads `PLACESITE_API_KEY` from your `.env` file (or environment).
If you still want the old URL flow, pass a URL or use `--image-url`.

The endpoint defaults to `http://127.0.0.1:5000/images`, but you can override
it with `--endpoint` or `PLACESITE_ENDPOINT` in your `.env`.

## Standalone admin script

The admin CLI talks to the admin endpoints on the running app and uses the
`X-Admin-Key` header.

```bash
python admin.py list-users
python admin.py create-user alice
python admin.py get-user alice
python admin.py revoke-key alice
python admin.py delete-user alice
```

The script reads `PLACESITE_ADMIN_KEY` from your `.env` file (or environment).
The script defaults to `http://127.0.0.1:5000`, and you can override that with
`--base-url` or `PLACESITE_ADMIN_ENDPOINT` in your `.env`.

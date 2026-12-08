"""The thumbnail worker: takes jobs off the queue, writes thumbnails, marks the photo ready."""
from photoshare import catalog, config, jobs, storage, thumbs


def shrink(data, size):
    # A real worker would resize here; the demo keeps the bytes and records the planned size.
    return data


def handle(photo_id):
    original = storage.get_original(photo_id)
    keys = {}
    for size in thumbs.plan(4000, 3000, config.THUMB_SIZES):
        keys[str(size)] = storage.put_thumb(photo_id, size, shrink(original, size))
    catalog.set_thumbs(photo_id, keys)
    jobs.announce(photo_id)


def run():
    while True:
        for photo_id, receipt in jobs.receive():
            handle(photo_id)
            jobs.done(receipt)

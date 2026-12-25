import time

from django.core.management.base import BaseCommand

from properties.models.property import Property
from properties.services.embeddings import EmbeddingError, embed_documents, property_to_text
from properties.services.semantic_search import text_hash

BATCH_SIZE = 20


class Command(BaseCommand):
    help = "Embed properties that have no embedding yet, or whose text has changed."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Re-embed everything")

    def handle(self, *args, **options):
        todo = []
        for prop in Property.objects.all():
            text = property_to_text(prop)
            digest = text_hash(text)
            if options["force"] or not prop.embedding or prop.embedding_hash != digest:
                todo.append((prop, text, digest))

        if not todo:
            self.stdout.write("Nothing to do. All properties are up to date.")
            return

        self.stdout.write(f"Embedding {len(todo)} properties...")
        done = 0
        for start in range(0, len(todo), BATCH_SIZE):
            batch = todo[start:start + BATCH_SIZE]
            try:
                vectors = embed_documents([text for _, text, _ in batch])
            except EmbeddingError as exc:
                self.stderr.write(f"Stopped: {exc} ({done} done, run the command again to continue)")
                return

            for (prop, _, digest), vector in zip(batch, vectors):
                prop.embedding = vector
                prop.embedding_hash = digest
                prop.save(update_fields=["embedding", "embedding_hash"])
                done += 1

            time.sleep(1)  # be gentle with the free-tier rate limit

        self.stdout.write(self.style.SUCCESS(f"Done. {done} properties embedded."))
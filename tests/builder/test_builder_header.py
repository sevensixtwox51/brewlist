"""The Deck Builder has the same Brewlist logo and name as the other pages, linking home."""
import app as A

fails = []


def check(what, ok, detail=""):
    print("ok  " if ok else "FAIL", what, "" if ok else detail)
    if not ok:
        fails.append(what)


page = A.render_builder_page()
mark = '<a class="wordmark" href="/" title="Back to the Brewlist home page"'
check("the builder shows the Brewlist logo and name, linking home", mark in page and "<h1>Brewlist</h1></a>" in page)
check("and still says it is the Deck Builder", '<p class="subtitle">Deck Builder:' in page)
check("leaving by it with unsaved changes asks first (every in-app link does)", "e.target.closest('a[href]')" in page and "leave-modal" in page)
check("with the same space above the title as the other pages", "main.builder > .page-header { padding-top:40px; }" in page)
print("FAILURES:", fails if fails else "none")

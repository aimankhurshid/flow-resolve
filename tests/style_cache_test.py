"""Saved caption styles are found by the name inside the clip's FieldsBlob (every inserted title is called "Fusion Title"),
exactly ("Slide Up" must not pick "Minimal Word Slide Up"), from this clip's styles.drt first, else any clip's."""
import os, sys, tempfile, zipfile
os.environ["FLOW_TOOLS"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine"))
import flow_engine as E


def el(name, start):
    blob = "000000020000007281" + E.style_blob_tag(name) + "4a5d"
    return ("<Element><Sm2TiItem DbId=\"x\"><FieldsBlob>%s</FieldsBlob><PrettyType>Fusion Title</PrettyType>"
            "<Name>Fusion Title</Name><Start>%d</Start><Duration>150</Duration></Sm2TiItem></Element>" % (blob, start))


def drt(key, els):
    d = os.path.join(E.CACHE, key); os.makedirs(d, exist_ok=True)
    with zipfile.ZipFile(os.path.join(d, "styles.drt"), "w") as z:
        z.writestr("SeqContainer/s.xml", "<Sm2TiTrack DbId=\"t\"><Items>%s</Items></Sm2TiTrack>" % "".join(els))


drt("other", [el("Minimal Word Slide Up", 108000), el("Slide Up", 108150)])
drt("mine", [el("Glow Pop Up", 108000)])
E.drt_seq = lambda f: (None, None, zipfile.ZipFile(f).read("SeqContainer/s.xml").decode())
E.clip_elements = lambda x: [m for m in x.split("</Element>") if "<Element>" in m]
got = E.cached_styles("mine", ["Glow Pop Up", "Slide Up", "Not There"])
assert got["Glow Pop Up"][0] == 108000 and got["Slide Up"][0] == 108150 and "Not There" not in got, got
assert E.style_blob_tag("Slide Up") == "2208" + b"Slide Up".hex()
print("style cache ok")

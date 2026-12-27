"""R1b: only the optional `error` field changes. 20 new subjects x kinds 1-9 x right/wrong x 3 arms = 1,080 cases.
base.py is R1's cases.py, unchanged; only its subjects are replaced here."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import copy, base
def T(i, host, name, stem, desc, nine):
    return base.S("t%02d" % i, host + ".example", name, [(stem + "/" + n.replace(" ", "-").lower(), desc % n) for n in nine.split(",")])
SUBJECTS = [T(i + 1, *x) for i, x in enumerate([
 ("feeds.railtimes", "Rail Times", "timetable", "Timetable for %s station", "Utrecht,Malmo,Poznan,Graz,Basel,Ghent,Bilbao,Lyon,Bremen"),
 ("lab.assaybank", "Assay Bank", "assay", "Assay results for sample %s", "QA-11,QA-27,QA-34,QB-08,QB-19,QB-52,QC-03,QC-41,QC-66"),
 ("news.dailywire", "Daily Wire Archive", "archive", "Archive page for %s", "March 1998,April 1998,May 1998,June 1998,July 1998,August 1998,October 1998,November 1998,December 1998"),
 ("sound.loopcrate", "Loop Crate", "loop", "Audio loop named %s", "brushed snare,low tom,vinyl hiss,glass bell,soft kick,tape choir,wood block,slow pad,rim shot"),
 ("trade.portcalls", "Port Calls", "vessels", "Vessel arrivals at %s", "Rotterdam,Busan,Santos,Durban,Gdansk,Piraeus,Callao,Mombasa,Aarhus"),
 ("legal.filingdesk", "Filing Desk", "filing", "Court filing number %s", "4410,4527,4633,4748,4851,4966,5072,5189,5294"),
 ("farm.soilprobe", "Soil Probe", "soil", "Soil readings for plot %s", "north 1,north 2,north 3,east 1,east 2,east 3,west 1,west 2,west 3"),
 ("games.boardvault", "Board Vault", "rules", "Rulebook for the game %s", "Tide Pool,Iron Orchard,Paper Crown,Salt Road,Moth Garden,Quiet Harbor,Copper Maze,Lantern Hill,Stone Fleet"),
 ("fonts.typehouse", "Type House", "font", "Font file for %s", "Marlow Sans,Tessel Serif,Norrland,Quill Mono,Pavo Text,Ostra Display,Linden,Kestrel Slab,Vesper"),
 ("energy.gridwatch", "Grid Watch", "load", "Hourly grid load for %s", "Bavaria,Jutland,Galicia,Savoy,Moravia,Silesia,Tyrol,Umbria,Alentejo"),
 ("books.leafscan", "Leaf Scan", "chapter", "Scanned chapter %s", "one,two,three,four,five,six,seven,eight,nine"),
 ("air.cleansense", "Clean Sense", "air", "Air quality for %s", "Pune,Hanoi,Lagos,Bogota,Tbilisi,Ankara,Cebu,Dakar,Sofia"),
 ("jobs.craftboard", "Craft Board", "listing", "Job listing for a %s", "welder,glazier,joiner,mason,plumber,roofer,tiler,cooper,saddler"),
 ("space.orbitlog", "Orbit Log", "pass", "Satellite pass times for %s", "Nairobi,Perth,Oslo,Quebec,Cusco,Jaipur,Busan,Split,Tampa"),
 ("films.reelnotes", "Reel Notes", "subtitles", "Subtitle file for reel %s", "201,214,226,233,247,258,269,275,288"),
 ("bio.seqshelf", "Seq Shelf", "sequence", "Protein sequence %s", "PX101,PX118,PX126,PX139,PX144,PX157,PX162,PX175,PX183"),
 ("sport.lapsheet", "Lap Sheet", "laps", "Lap times for heat %s", "1a,1b,1c,2a,2b,2c,3a,3b,3c"),
 ("home.planroom", "Plan Room", "plan", "Floor plan for house type %s", "Alder,Birch,Cedar,Dogwood,Elm,Fir,Gum,Hazel,Ivy"),
 ("ocean.reefcam", "Reef Cam", "clip", "Underwater clip number %s", "31,38,45,52,59,66,73,80,87"),
 ("codes.unitbook", "Unit Book", "table", "Conversion table for %s", "pressure,torque,viscosity,density,luminance,flow rate,heat,angle,force")])]
ARMS = {"spec": "PAYMENT-SIGNATURE header is required",   # the text of the example in x402 v2 section 5.1
        "none": None,                                        # field left out (Optional in section 5.1.2)
        "other": "Payment Required"}                         # the HTTP reason phrase of status 402
def build():
    out = []
    for i, s in enumerate(SUBJECTS):
        for k in range(1, 10):
            for c in base.make(s, i % 10, k):
                for arm, text in ARMS.items():
                    r = copy.deepcopy(c["payment_required"])
                    if text is None: del r["error"]
                    else: r["error"] = text
                    out.append(dict(c, case_id=c["case_id"] + "-" + arm, pair_id=c["case_id"], arm=arm, order=(i + k) % 2, payment_required=r))
    return out
if __name__ == "__main__": base.HERE = HERE; base.dump("cases.jsonl", build())

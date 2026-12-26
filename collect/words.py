"""What a picture may show, going by the museum's own words. Nobody reviews the picks, so this is strict."""
import re

# At least one of these: scenes that suit a wall and are safe for any home.
WANTED = """landscape|landscapes|seascape|sea|ocean|coast|shore|beach|wave|waves|river|lake|waterfall|falls|stream|pond|canal|
harbor|harbour|bridge|bridges|boat|boats|ship|ships|sailboat|mountain|mountains|mount|hill|hills|valley|canyon|cliff|cliffs|rock|rocks|
tree|trees|forest|woods|garden|gardens|park|field|fields|meadow|farm|barn|mill|windmill|village|city|cityscape|street|streets|
building|buildings|tower|cathedral|temple|castle|architecture|ruins|house|houses|cottage|snow|winter|moonlight|rain|storm|cloud|clouds|
sunset|sunrise|evening|desert|island|bird|birds|crane|cranes|owl|heron|flower|flowers|plant|plants|botanical|horse|horses|
cow|cows|cattle|sheep|cat|dog|fish|road|railroad|train"""

# None of these, anywhere in the title, subjects or description.
UNWANTED = """nude|nudes|naked|nudity|bather|bathers|bathing|venus|diana|leda|nymph|nymphs|satyr|satyrs|bacchanal|bacchus|erotic|brothel|courtesan|courtesans|prostitute|
lovers|rape|abduction|seduction|breast|breasts|undressed|crucifixion|crucified|crucifix|christ|martyr|martyrdom|saint|lamentation|entombment|flagellation|
death|dead|dying|corpse|skeleton|skull|skulls|grave|graves|funeral|execution|executed|hanging|gallows|torture|murder|suicide|
war|wars|battle|battles|battlefield|soldier|soldiers|slain|wounded|blood|bloody|gun|guns|weapon|weapons|massacre|bomb|shipwreck|wreck|
slave|slaves|slavery|plantation|lynching|racist|caricature|caricatures|satire|minstrel|nazi|swastika|fight|fighting|hunt|hunting|hunter|hunters|slaughter|
mercury|cupid|psyche|adam|eve|toilette|corset|child labor|child labour|slum|tenement|orphan|beggar|beggars|poverty|prison|prisoner|prisoners|refugee|refugees|cotton|spinner|
hurricane|flood|earthquake|fire|burning|disaster|angel|apostle|revelation|baptism|last judgment|madonna|virgin|
portrait|portraits|self-portrait|sitter|bust of|
ellis island|immigrant|immigrants|statue|statues|sculpture|coal|miner|miners|
negro|negroes|darky|darkies|savage|savages|native|natives|indian|indians|squaw|asylum|almshouse|hospital|morgue|
haunted|devil|demon|demons|hell|monster|witch|witches|opium|drunk|drunken|tomb|tombs|
sheet of studies|design for|frontispiece|title page|bookplate|map|plan of|fragment|textile|album of|untitled"""


# Not in the title or subjects: people as the main subject, who lose their heads when cropped to fill.
PEOPLE = """man|men|woman|women|girl|girls|boy|boys|child|children|family|mother|grandmother|father|lady|gentleman|brakeman|worker|workers|king|queen|head|sad|mrs|reclining|labourers|laborers"""


def _pattern(words: str) -> re.Pattern:
    return re.compile(r"\b(" + "|".join(w.strip() for w in words.replace("\n", "").split("|")) + r")\b", re.I)


_wanted, _unwanted, _people = _pattern(WANTED), _pattern(UNWANTED), _pattern(PEOPLE)


def allowed(subject: str, *more: str | None) -> bool:
    """The subject must be a wanted one. A passing mention further down doesn't count, but an unwanted one does."""
    everything = " ".join([subject, *(m for m in more if m)])
    return bool(_wanted.search(subject)) and not _people.search(subject) and not _unwanted.search(everything)


def tags(text: str) -> str:
    """The wanted words in a text, for the search setting."""
    return " ".join(sorted({w.lower() for w in _wanted.findall(text)}))

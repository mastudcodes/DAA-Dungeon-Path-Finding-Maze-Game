"""Three authored DAG adventures and their physical corridor layouts."""
from dataclasses import dataclass

from dungeon_data import DungeonGraph, DungeonLevel, default_level


@dataclass(frozen=True)
class Adventure:
    number: int
    title: str
    difficulty: str
    description: str
    level: DungeonLevel
    rooms: dict
    paths: dict
    signposts: dict
    theme: str


KEEP_ROOMS = {
    0:(110,375,"THE DESCENT"),1:(330,210,"LOST ARCHIVE"),
    2:(330,530,"FUNGAL HOLLOW"),3:(565,165,"SILENT CRYPT"),
    4:(565,375,"GILDED VAULT"),5:(565,605,"CRYSTAL GROTTO"),
    6:(810,375,"WARDEN'S SHRINE"),7:(1010,375,"THE RIFT")}
KEEP_PATHS = {
    (0,1):((110,375),(110,210),(330,210)),
    (0,2):((110,375),(110,530),(330,530)),
    (1,3):((330,210),(445,210),(445,165),(565,165)),
    (1,4):((330,210),(330,375),(565,375)),
    (2,4):((330,530),(330,445),(565,445),(565,375)),
    (2,5):((330,530),(445,530),(445,605),(565,605)),
    (3,6):((565,165),(810,165),(810,375)),
    (4,6):((565,375),(810,375)),
    (5,6):((565,605),(810,605),(810,375)),(6,7):((810,375),(1010,375))}
KEEP_SIGNS={(0,1):(110,280),(0,2):(110,465),(1,3):(445,185),
            (1,4):(330,305),(2,4):(450,445),(2,5):(445,575),
            (3,6):(700,165),(4,6):(700,375),(5,6):(700,605),(6,7):(910,375)}

EMBER_ROOMS={0:(105,375,"ASHEN GATE"),1:(320,180,"BONE LIBRARY"),
    2:(320,375,"CINDER HALL"),3:(320,570,"DROWNED CELL"),4:(565,180,"ROYAL TOMB"),
    5:(565,375,"EMBER VAULT"),6:(565,570,"SMUGGLER'S DEN"),
    7:(805,375,"FIRE WARD"),8:(1010,375,"EMBER RIFT")}
EMBER_PATHS={
    (0,1):((105,375),(105,180),(320,180)),
    (0,2):((105,375),(320,375)),(0,3):((105,375),(105,570),(320,570)),
    (1,4):((320,180),(565,180)),
    (1,5):((320,180),(320,285),(565,285),(565,375)),
    (2,5):((320,375),(565,375)),
    (2,6):((320,375),(320,465),(565,465),(565,570)),
    (3,6):((320,570),(565,570)),
    (4,7):((565,180),(805,180),(805,375)),
    (5,7):((565,375),(805,375)),
    (6,7):((565,570),(805,570),(805,375)),(7,8):((805,375),(1010,375))}
EMBER_SIGNS={(0,1):(105,280),(0,2):(215,375),(0,3):(105,475),
    (1,4):(440,180),(1,5):(440,285),(2,5):(440,375),(2,6):(440,465),
    (3,6):(440,570),(4,7):(690,180),(5,7):(690,375),(6,7):(690,570),(7,8):(910,375)}

ASTRAL_ROOMS={0:(95,375,"STARFALL GATE"),1:(300,170,"MOON ARCHIVE"),
    2:(300,375,"MIRROR HALL"),3:(300,580,"ABYSSAL WELL"),4:(515,170,"ORACLE'S TOMB"),
    5:(515,375,"PRISM VAULT"),6:(515,580,"STELLAR CACHE"),
    7:(755,230,"NORTH SENTINEL"),8:(755,525,"SOUTH SENTINEL"),9:(1010,375,"ASTRAL RIFT")}
ASTRAL_PATHS={
    (0,1):((95,375),(95,170),(300,170)),(0,2):((95,375),(300,375)),
    (0,3):((95,375),(95,580),(300,580)),(1,4):((300,170),(515,170)),
    (2,5):((300,375),(515,375)),(3,6):((300,580),(515,580)),
    (4,5):((515,170),(515,375)),(4,7):((515,170),(755,170),(755,230)),
    (5,6):((515,375),(515,580)),(5,7):((515,375),(640,375),(640,230),(755,230)),
    (6,8):((515,580),(650,580),(650,525),(755,525)),
    (7,8):((755,230),(755,525)),(7,9):((755,230),(1010,230),(1010,375)),
    (8,9):((755,525),(1010,525),(1010,375))}
ASTRAL_SIGNS={(0,1):(95,275),(0,2):(200,375),(0,3):(95,475),
    (1,4):(405,170),(2,5):(405,375),(3,6):(405,580),(4,5):(515,270),
    (4,7):(635,170),(5,6):(515,480),(5,7):(640,300),
    (6,8):(650,550),(7,8):(755,385),(7,9):(900,230),(8,9):(900,525)}

ADVENTURES=(
    Adventure(1,"The Sunken Keep","APPRENTICE","Learn the price of a passage and find the lost vault.",
              default_level(),KEEP_ROOMS,KEEP_PATHS,KEEP_SIGNS,"keep"),
    Adventure(2,"Ember Catacombs","EXPLORER","Three branches conceal a narrow route through the ashes.",
        DungeonLevel(DungeonGraph((0,4,12,12,8,18,24,6,0),
            ((0,1,2),(0,2,3),(0,3,4),(1,4,3),(1,5,4),(2,5,2),
             (2,6,4),(3,6,3),(4,7,3),(5,7,3),(6,7,2),(7,8,2))),0,8,12,42),
        EMBER_ROOMS,EMBER_PATHS,EMBER_SIGNS,"ember"),
    Adventure(3,"Astral Citadel","PATHFINDER","Chain the prism vault and stellar cache before the final rift.",
        DungeonLevel(DungeonGraph((0,4,12,16,6,18,24,8,10,0),
            ((0,1,2),(0,2,3),(0,3,3),(1,4,2),(2,5,2),(3,6,3),(4,5,1),
             (4,7,3),(5,6,2),(5,7,9),(6,8,3),(7,8,1),(7,9,3),(8,9,4))),0,9,14,55),
        ASTRAL_ROOMS,ASTRAL_PATHS,ASTRAL_SIGNS,"astral"))


def adventure_for_level(level):
    """Diagnostic variants may change resources while retaining a map topology."""
    topology={(u,v) for u,v,_ in level.graph.edges}
    for adventure in ADVENTURES:
        if level.graph.room_count==len(adventure.rooms) and topology==set(adventure.paths):
            return adventure
    raise ValueError("No authored visual layout matches this dungeon topology.")


def get_adventure(number):
    if type(number) is not int or not 1<=number<=len(ADVENTURES):
        raise ValueError("Level must be 1, 2 or 3.")
    return ADVENTURES[number-1]

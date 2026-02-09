import shapely
from pyogrio.errors import DataSourceError
import geopandas as gpd
import csv
from itertools import count
from pyproj import Geod

geod = Geod(ellps="WGS84")

# This would be used if we wanted to use time as the unit of heuristic, dividing the length by its maxspeed below
roadClasses = {'droga wewnętrzna': 20, 'droga dojazdowa': 30, 'droga lokalna': 50, 'droga zbiorcza': 70,
               'droga główna': 70, 'droga główna ruchu przyśpieszonego': 100, 'droga ekspresowa': 120, 'autostrada': 140,
               'A':140,'S':120,'GP':100,'G':70,'Z':70,'L':50,'D':30,'I':20}

# Neo4j A* heuristic is the spherical distance between nodes, so in order to make the heuristic suitable (always optimistic)
# we need to artificially increase the weigth of the road
roadClassesM = {'droga wewnętrzna': 7, 'droga dojazdowa': 5, 'droga lokalna': 4, 'droga zbiorcza': 2,
               'droga główna': 2, 'droga główna ruchu przyśpieszonego': 1.3, 'droga ekspresowa': 1.2, 'autostrada': 1.1,
               'A':1.1,'S':1.2,'GP':1.3,'G':2,'Z':2,'L':4,'D':5,'I':7}


# A* in Neo4j is using lat lon coordinates for heuristic and calculates its value in nautical miles
def toNauticalMile(length):
    return length / 1852

columnNames = {'klasa_drogi', 'klasa_drog', 'klasadrogi'}


def makeCSVs(shapePath: str, nodeCSV: str = 'node1.csv', edgeCSV: str = 'edge1.csv'):
    latLonIdMap = {} 
    id_counter = count(1)
    
    def getNodeId(latLonId):
        if latLonId not in latLonIdMap:
            latLonIdMap[latLonId] = next(id_counter)
        return latLonIdMap[latLonId]
    
    try:
        lines = gpd.read_file(shapePath)
    except DataSourceError:
        print("Błąd odczytu pliku")
        return None

    lines.columns = lines.columns.str.lower()

    if 'geometry' not in lines.columns:
        print('Brak geometrii')
        return None

    # sprawdzenie kilku możliwości nazwy kolumny z klasą drogi
    colNameIntersection = columnNames.intersection(list(lines.columns))

    if len(colNameIntersection) == 0:
        print('Brak informacji o klasie drogi')
        return

    colName = colNameIntersection.pop()
    
    lines = lines.to_crs("EPSG:4326")

    with open(edgeCSV,'w',newline='') as edges:
        writer = csv.writer(edges,delimiter=',')
        writer.writerow(['node1','node2','weight','length','geometry'])
        for line in lines.itertuples():
            e1 = '_'.join(tuple(format(val,".5f") for val in line.geometry.coords[0]))
            e2 = '_'.join(tuple(format(val,".5f") for val in line.geometry.coords[-1]))
      
            e1Id = getNodeId(e1)
            e2Id = getNodeId(e2)
            
            lineGeometry = [[pt[0],pt[1]] for pt in line.geometry.coords]

            
            lineLength = toNauticalMile(geod.geometry_length(line.geometry))
            writer.writerow([e1Id,e2Id,format(lineLength * roadClassesM[getattr(line, colName)],".5f"),format(lineLength,".5f"),lineGeometry])

    with open(nodeCSV,'w',newline='') as nodes:
        writer = csv.writer(nodes,delimiter=',')
        writer.writerow(['Id','lat','lon'])
        for n in latLonIdMap.keys():
            lon, lat = n.split('_')
            writer.writerow([latLonIdMap[n],lat,lon])





# makeCSVs(r"C:\Users\rafda\PW\pag2\projekt1\drogiMaly.shp",nodeCSV='dfsNode.csv',edgeCSV='fsdEdge.csv')
makeCSVs(r'shapefile/marki.shp')


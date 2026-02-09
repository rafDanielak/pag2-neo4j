from __future__ import annotations

from math import isclose
import os
from flask import Flask, request, jsonify, send_from_directory

from database import getDB

app = Flask(__name__, static_folder="web/static", static_url_path="/")

@app.route("/")
def index():
    try:
        getDB()
    except ConnectionError:
        return send_from_directory(app.static_folder,'error.html')
    else:
        return send_from_directory(app.static_folder, "index.html")


@app.route("/api/selectNode", methods=['POST'])
def api_close_node_selection():
    driver = getDB()
    
    coords = request.get_json(silent=True) or {}
    click_lat = coords.get("click_lat")
    click_lon = coords.get("click_lon")
    print(click_lat,click_lon)
    with driver.session(database='roadgraph') as session:
        result = session.run("""
            MATCH (n)
            WHERE n.lat > $x - 0.0005 AND n.lat < $x + 0.0005 AND n.lon > $y - 0.0005 AND n.lon < $y + 0.0005
            RETURN n.Id, n.lat, n.lon; """,
            x=click_lat,
            y=click_lon,
            database='roadgraph')    
    
        resList = []
        for record in result:
            resList.append({
                'id': record['n.Id'],
                'lon': record['n.lon'],
                'lat': record['n.lat']
            })
            
        return jsonify(resList)


@app.route("/api/path", methods=["POST"])
def api_path():
    data = request.get_json(silent=True) or {}
    start = data.get("start_id")
    end = data.get("end_id")
    criteria = data.get("criteria")  # "shortest" albo "fastest"
    use_dijkstra = data.get("use_dijkstra", False)

    if not start or not end:
        return jsonify({"ok": False, "error": "Podaj 'start_id' i 'end_id'"}), 400
    
    if criteria == "shortest":
        graphName = 'graphLen'
        weightProperty = 'length'
    else:
        graphName = 'graphWei'
        weightProperty = 'weight'

    driver = getDB()
    with driver.session(database='roadgraph') as session:
        if use_dijkstra:
            result = session.run("""
                    MATCH (s:Inter {Id: $sId})
                    MATCH (e:Inter {Id: $eId})
                    CALL gds.shortestPath.dijkstra.stream($graph, {
                        sourceNode: id(s),
                        targetNode: id(e),
                        relationshipWeightProperty: $prop
                    })
                    YIELD nodeIds
                    UNWIND nodeIds as nodeId
                    RETURN gds.util.asNode(nodeId).Id AS id, gds.util.asNode(nodeId).lat AS lat, gds.util.asNode(nodeId).lon AS lon;
                """,
                sId=start,
                eId=end,
                graph=graphName,
                prop=weightProperty)
            
        else:
            result = session.run("""
                    MATCH (s:Inter {Id: $sId})
                    MATCH (e:Inter {Id: $eId})
                    CALL gds.shortestPath.astar.stream($graph, {
                        sourceNode: id(s),
                        targetNode: id(e),
                        relationshipWeightProperty: $prop,
                        latitudeProperty: 'lat',
                        longitudeProperty: 'lon'
                    })
                    YIELD nodeIds
                    UNWIND nodeIds as nodeId
                    RETURN gds.util.asNode(nodeId).Id AS id, gds.util.asNode(nodeId).lat AS lat, gds.util.asNode(nodeId).lon AS lon;
                """,
                sId=start,
                eId=end,
                graph=graphName,
                prop=weightProperty)
            
        result = list(result)
        
        nodesCoords = []
        
        for i in range(len(result)):
            node = result[i]
            
            if node['id'] == end:
                nodesCoords.append([node['lat'],node['lon']])
                break
            
            nextNode = result[i+1]
            lineResult = session.run(f"""
                        MATCH (n:Inter {{Id: $start}})-[r]-(m:Inter {{Id: $end}})
                        RETURN r.{weightProperty}, r.geometry
                        ORDER BY r.{weightProperty} ASC
                        LIMIT 1
                        """,
                        start=node['id'],
                        end=nextNode['id'])
            
            
            # here we're casting string thats the result of a query - parametrer geometry of a road, to a list
            res = eval(lineResult.single()['r.geometry'])
            
            
            # the order of points making a road gets reversed if its not following the direction of the path we want 
            if (not isclose(node["lon"],res[0][0],abs_tol=1e-4)) or (not isclose(node["lat"],res[0][1],abs_tol= 1e-4)):
                res = res[::-1]
            
                
            for pt in res[:-1]:
                nodesCoords.append([pt[1],pt[0]])
          
    if len(nodesCoords) == 0:
        return jsonify({"ok": False, "error": "Nie znaleziono ścieżki."}), 404
  
            
    pathGeoJSON = {
        "ok": True,
        "feature": {
            "type": "Feature",
            "geometry": {
                "type": "LineString",
                "coordinates": nodesCoords},
            "properties": {
                "id":0
            }
        }
    }
    return jsonify(pathGeoJSON)
        

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    app.run(host="0.0.0.0", port=port, debug=True)

import atexit
from neo4j import GraphDatabase
from flask import g, current_app

URI = "neo4j://127.0.0.1:7687"
AUTH = ("neo4j", "password")

def check_graph_existence(driver : GraphDatabase.driver, graph_name, prop):
    print(f'Looking for graph "{graph_name}" ...')
    graphCheckRecords = driver.execute_query("CALL gds.graph.list($name)",name=graph_name,database_='roadgraph').records

    if len(graphCheckRecords) == 0:
        create_graph_projection(driver, graph_name, prop)
    else:
        row = graphCheckRecords[0]
        print(f'graph "{row['graphName']}" found with {row['nodeCount']} nodes and {row['relationshipCount']} relationships')
        

def create_graph_projection(driver : GraphDatabase.driver, graph_name, prop):
    print(f'no "{graph_name}" graph found, projecting new graph ...')
    createGraphSummary = driver.execute_query(
        """
        CALL gds.graph.project(
        $name,
        {
            Inter: {
            properties: ['lat', 'lon']
            }
        },
        {
            WAY: {
            orientation: 'UNDIRECTED',
            properties: $property
            }
        }
        );

        """,
        name=graph_name,
        property=prop,
        database_='roadgraph').summary
    
    print(f'graph {graph_name} created in {createGraphSummary.result_available_after}')


def getDB():
    if not hasattr(current_app,'db_driver'):
        print('**************\n'*10)
        print('Connecting to neo4j database ...')
        db_driver = GraphDatabase.driver(URI, auth=AUTH)
        
        try:
            db_driver.verify_connectivity()
        except:
            raise ConnectionError("Error connecting to database, is it running?")
        
        else:    
            print(f'Connection at {URI} successful')
            
            current_app.db_driver = db_driver
            
            r,k,m = db_driver.execute_query("CALL db.labels()",database_='roadgraph')
            print(r)
            
            check_graph_existence(db_driver,'graphLen','length')
            check_graph_existence(db_driver,'graphWei','weight')
            
    return current_app.db_driver
        
def closeDB(e=None):
    # We access the driver directly from the app object where we stored it
    if hasattr(current_app, 'db_driver'):
        print("Shutting down Neo4j driver...")
        atexit.register(current_app.db_driver.close())
        
        
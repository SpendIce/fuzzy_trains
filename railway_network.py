import json
import math
import networkx as nx
from typing import List, Dict, Optional, Tuple


class Node:
    """
    Representa un nodo en la red ferroviaria (Estación, Cambio de agujas o Conector).
    Basado en la estructura de datos definida en el reporte[cite: 74].
    """

    def __init__(self, node_id: int, x: float, y: float, node_type: str = "Connector"):
        self.id = node_id
        self.x = x
        self.y = y
        self.type = node_type  # 'Station', 'Switch', 'Connector'

    def to_dict(self) -> Dict:
        """Serializa el nodo a un diccionario para exportación JSON."""
        return {
            "id": self.id,
            "x": self.x,
            "y": self.y,
            "type": self.type
        }

    @staticmethod
    def from_dict(data: Dict) -> 'Node':
        """Crea una instancia de Node desde un diccionario."""
        return Node(data["id"], data["x"], data["y"], data["type"])


class Edge:
    """
    Representa un segmento de vía (arista) que conecta dos nodos.
    Almacena propiedades físicas como longitud y gradiente[cite: 75].
    """

    def __init__(self, source_id: int, target_id: int, length: float,
                 max_speed: float = 80.0, gradient: float = 0.0):
        self.source_id = source_id
        self.target_id = target_id
        self.length = length
        self.max_speed = max_speed  # En km/h
        self.gradient = gradient  # Porcentaje (-5% a +5%) [cite: 130]
        self.occupancy: List[str] = []  # Lista de IDs de trenes en este segmento

    def to_dict(self) -> Dict:
        """Serializa la arista a un diccionario."""
        return {
            "source_id": self.source_id,
            "target_id": self.target_id,
            "length": self.length,
            "max_speed": self.max_speed,
            "gradient": self.gradient
        }

    @staticmethod
    def from_dict(data: Dict) -> 'Edge':
        """Crea una instancia de Edge desde un diccionario."""
        return Edge(
            data["source_id"],
            data["target_id"],
            data["length"],
            data.get("max_speed", 80.0),
            data.get("gradient", 0.0)
        )


class RailwayNetwork:
    """
    Gestiona el grafo de la red ferroviaria.
    Utiliza networkx para cálculos de ruta (distancia al objetivo)[cite: 188].
    Implementa la capa de datos descrita en el Módulo 1[cite: 69].
    """

    def __init__(self):
        self.nodes: Dict[int, Node] = {}
        self.edges: List[Edge] = []
        self.graph = nx.DiGraph()  # Grafo dirigido para representar las vías

    def add_node(self, node_id: int, x: float, y: float, node_type: str = "Connector"):
        """Añade un nodo al grafo y a la estructura interna."""
        if node_id in self.nodes:
            raise ValueError(f"Node ID {node_id} already exists.")

        node = Node(node_id, x, y, node_type)
        self.nodes[node_id] = node
        self.graph.add_node(node_id, pos=(x, y), type=node_type)

    def add_edge(self, source_id: int, target_id: int, max_speed: float = 80.0, gradient: float = 0.0):
        """
        Crea una conexión entre dos nodos. Calcula la longitud Euclidiana automáticamente
        como base para la longitud del riel[cite: 245].
        """
        if source_id not in self.nodes or target_id not in self.nodes:
            raise ValueError("Source or Target node does not exist.")

        n1 = self.nodes[source_id]
        n2 = self.nodes[target_id]

        # Calcular distancia Euclidiana (hipotenusa)
        length = math.sqrt((n2.x - n1.x) ** 2 + (n2.y - n1.y) ** 2)

        edge = Edge(source_id, target_id, length, max_speed, gradient)
        self.edges.append(edge)

        # Añadir al grafo networkx con peso = longitud
        self.graph.add_edge(source_id, target_id, object=edge, weight=length)

    def get_edge_data(self, source_id: int, target_id: int) -> Optional[Edge]:
        """Recupera el objeto Edge entre dos nodos específicos."""
        if self.graph.has_edge(source_id, target_id):
            return self.graph[source_id][target_id]['object']
        return None

    def get_shortest_distance(self, current_node: int, target_node: int) -> float:
        """
        Calcula la distancia de ruta más corta al objetivo.
        Crucial para la variable de entrada fuzzy 'Distance to Target' ($D_t$).
        """
        try:
            return nx.shortest_path_length(self.graph, source=current_node, target=target_node, weight='weight')
        except nx.NetworkXNoPath:
            return float('inf')

    def get_gradient_at_location(self, source_id: int, target_id: int) -> float:
        """Retorna el gradiente del tramo actual."""
        edge = self.get_edge_data(source_id, target_id)
        if edge:
            return edge.gradient
        return 0.0

    def save_network(self, filename: str):
        """Guarda la topología de la red en JSON[cite: 77, 251]."""
        data = {
            "nodes": [n.to_dict() for n in self.nodes.values()],
            "edges": [e.to_dict() for e in self.edges]
        }
        with open(filename, 'w') as f:
            json.dump(data, f, indent=4)
        print(f"Network saved to {filename}")

    def load_network(self, filename: str):
        """Carga la topología desde un archivo JSON."""
        try:
            with open(filename, 'r') as f:
                data = json.load(f)

            # Limpiar estado actual
            self.nodes.clear()
            self.edges.clear()
            self.graph.clear()

            # Reconstruir nodos
            for n_data in data["nodes"]:
                self.add_node(n_data["id"], n_data["x"], n_data["y"], n_data["type"])

            # Reconstruir aristas (Notar que add_edge recalcula length, pero aquí podríamos confiar en el JSON)
            for e_data in data["edges"]:
                # Usamos la lógica interna para asegurar consistencia con el grafo networkx
                self.add_edge(
                    e_data["source_id"],
                    e_data["target_id"],
                    e_data["max_speed"],
                    e_data["gradient"]
                )
            print(f"Network loaded from {filename}")

        except FileNotFoundError:
            print("File not found. Starting with empty network.")


# --- Bloque de Prueba Rápida (Main) ---
if __name__ == "__main__":
    # Ejemplo de uso simple para verificar funcionalidad
    net = RailwayNetwork()

    # Crear una línea simple: Estación A -> Nodo -> Estación B
    net.add_node(1, 100, 100, "Station")  # Estación A
    net.add_node(2, 300, 100, "Connector")
    net.add_node(3, 500, 100, "Station")  # Estación B

    # Conectar (con gradiente cuesta abajo en el segundo tramo)
    net.add_edge(1, 2, max_speed=80, gradient=0.0)
    net.add_edge(2, 3, max_speed=60, gradient=-2.0)  # Downhill

    # Verificar cálculos
    dist = net.get_shortest_distance(1, 3)
    print(f"Distancia total (Ruta más corta 1->3): {dist:.2f} metros")

    # Verificar persistencia
    net.save_network("test_network.json")
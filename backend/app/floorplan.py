"""Read the shared apartment plan and route the resident through its doorways."""
from heapq import heapify, heappop, heappush
from json import loads
from math import hypot
from pathlib import Path


APARTMENT = loads(Path(__file__).with_name('apartment.json').read_text(encoding='utf-8'))
WAYPOINTS = APARTMENT['waypoints']
LINKS = APARTMENT['links']
POSITION_TOLERANCE = 1e-6
ROOM_BOUNDARIES = {
    'x': {room['bounds'][edge] for room in APARTMENT['rooms'].values() for edge in (0, 2)},
    'z': {room['bounds'][edge] for room in APARTMENT['rooms'].values() for edge in (1, 3)},
}
NEIGHBORS = {node: [] for node in WAYPOINTS}
for a, b in LINKS:
    first, second = WAYPOINTS[a], WAYPOINTS[b]
    distance = hypot(first['x'] - second['x'], first['z'] - second['z'])
    NEIGHBORS[a].append((b, distance))
    NEIGHBORS[b].append((a, distance))


def room_at(x, z):
    for name, room in APARTMENT['rooms'].items():
        left, back, right, front = room['bounds']
        if left <= x <= right and back <= z <= front:
            return name
    return None


def _room_sections(first, second):
    dx, dz = second['x'] - first['x'], second['z'] - first['z']
    cuts = {0, 1}
    for axis, change in (('x', dx), ('z', dz)):
        if change:
            for boundary in ROOM_BOUNDARIES[axis]:
                along = (boundary - first[axis]) / change
                if 0 < along < 1:
                    cuts.add(along)
    cuts = sorted(cuts)
    for start, end in zip(cuts, cuts[1:]):
        midpoint = (start + end) / 2
        yield room_at(first['x'] + dx * midpoint, first['z'] + dz * midpoint), end - start


def path_rooms(position, targets):
    """Describe rooms crossed by the actual route segments in travel order."""
    start = room_at(position['x'], position['z'])
    rooms = [start] if start else []
    previous = position
    for point in targets:
        for room, _ in _room_sections(previous, point):
            if room and (not rooms or rooms[-1] != room):
                rooms.append(room)
        previous = point
    return rooms


def _travel_cost(first, second, distance, lights):
    if lights is None or distance == 0:
        return distance
    dark_fraction = sum(fraction for room, fraction in _room_sections(first, second)
                        if not lights.get(room, False))
    return distance * (1 + 2 * dark_fraction)


def _origin(position):
    distances = {node: hypot(position['x'] - point['x'], position['z'] - point['z'])
                 for node, point in WAYPOINTS.items()}
    nearest = min(distances, key=distances.get)
    if distances[nearest] <= POSITION_TOLERANCE:
        return {nearest: distances[nearest]}, None
    for a, links in NEIGHBORS.items():
        for b, length in links:
            if distances[a] + distances[b] <= length + POSITION_TOLERANCE:
                # Split the occupied segment at the actor's position. The full edge is
                # excluded so a route cannot cross the origin again after it starts.
                return {a: distances[a], b: distances[b]}, frozenset((a, b))
    raise ValueError('当前位置不在户型通行路径上')


def _waypoint_route(path, start):
    nodes = path[1:] if start[path[0]] <= POSITION_TOLERANCE else path
    return [WAYPOINTS[node].copy() for node in nodes]


def _shortest_route(position, target, start, occupied_edge, lights=None):
    cost = {node: _travel_cost(position, WAYPOINTS[node], distance, lights)
            for node, distance in start.items()}
    queue = [(amount, node) for node, amount in cost.items()]
    heapify(queue)
    previous = {}
    while queue:
        amount, node = heappop(queue)
        if amount != cost[node]:
            continue
        if node == target:
            path = [node]
            while node in previous:
                node = previous[node]
                path.append(node)
            return _waypoint_route(list(reversed(path)), start)
        for neighbor, length in NEIGHBORS[node]:
            if occupied_edge and node in occupied_edge and neighbor in occupied_edge:
                continue
            candidate = amount + _travel_cost(WAYPOINTS[node], WAYPOINTS[neighbor], length, lights)
            if candidate < cost.get(neighbor, float('inf')):
                cost[neighbor] = candidate
                previous[neighbor] = node
                heappush(queue, (candidate, neighbor))
    raise ValueError('当前户型无法到达目标')


def _living_detour(position, target, start, occupied_edge, direct):
    if 'living' in path_rooms(position, direct):
        return None
    # The apartment has one loop. Enumerate the simple paths between these nodes
    # so an alternative cannot be assembled by walking a spur and backtracking.
    paths = [(distance, (node,)) for node, distance in start.items()]
    best = None
    best_distance = float('inf')
    while paths:
        distance, path = paths.pop()
        node = path[-1]
        if distance >= best_distance:
            continue
        if node == target:
            route = _waypoint_route(path, start)
            if 'living' in path_rooms(position, route):
                best, best_distance = route, distance
            continue
        for neighbor, length in NEIGHBORS[node]:
            if neighbor not in path and not (occupied_edge and node in occupied_edge and neighbor in occupied_edge):
                paths.append((distance + length, (*path, neighbor)))
    return best


def route_options(position, object_name, lights):
    """Expose only physically different alternatives to the shortest path."""
    target = APARTMENT['targets'][object_name]
    start, occupied_edge = _origin(position)
    direct = _shortest_route(position, target, start, occupied_edge)
    options = {'direct': direct}
    preferred = _shortest_route(position, target, start, occupied_edge, lights)
    if preferred != direct:
        options['prefer_lit'] = preferred
    detour = _living_detour(position, target, start, occupied_edge, direct)
    if detour is not None:
        options['via_living'] = detour
    return options


def route_to(position, object_name, *, lights=None, prefer_lit=False, via_living=False):
    """Start from the actual segment so a mid-walk turn cannot cut a corner."""
    target = APARTMENT['targets'][object_name]
    start, occupied_edge = _origin(position)
    direct = _shortest_route(position, target, start, occupied_edge, lights if prefer_lit and not via_living else None)
    if via_living:
        return _living_detour(position, target, start, occupied_edge, direct) or direct
    return direct

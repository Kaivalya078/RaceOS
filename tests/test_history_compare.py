from app.history.compare import circuit_cards, driver_rows, engine_payloads, teammate_graph


def res(race, year, driver, pos, team="ferrari", engine="ferrari", q=None, pole=False, pts=0.0, circuit="monza"):
    return {"race_id": race, "year": year, "round": race, "date": f"{year}-06-{race:02d}", "slug": f"{race:02d}-x",
            "name": f"GP {race}", "circuit_id": circuit, "driver_id": driver, "constructor_id": team,
            "engine_manufacturer_id": engine, "position_number": pos, "position_text": str(pos) if pos else "DNF",
            "race_qualification_position_number": q, "race_pole_position": pole, "race_points": pts}


def test_driver_rows_keep_a_shared_drive_once_at_its_best():
    rows = driver_rows([res(1, 1955, "fangio", 4, q=2), res(1, 1955, "fangio", 1, q=2, pole=True, pts=8)])
    assert rows == {"fangio": [[1955, 1, "01-x", "ferrari", 1, 2, 8.0, 1]]}


def test_teammate_edge_carries_the_first_season_they_shared():
    g = teammate_graph([res(2, 1956, "a", 1), res(2, 1956, "b", 2), res(1, 1955, "a", 1), res(1, 1955, "b", 3),
                        res(1, 1955, "c", 2, team="maserati")])
    a, b = g["ids"].index("a"), g["ids"].index("b")
    assert g["adj"][a] == [[b, 1955, g["teams"].index("ferrari")]]
    assert g["adj"][g["ids"].index("c")] == []


def test_circuit_card_pole_to_win_rate_and_top_winners():
    races = [{"id": 1, "circuit_id": "monza", "run": True, "year": 2020}, {"id": 2, "circuit_id": "monza", "run": True,
                                                                          "year": 2021}]
    results = [res(1, 2020, "a", 1, pole=True), res(2, 2021, "a", 1, team="mclaren"), res(2, 2021, "b", 2, pole=True)]
    circuits = [{"id": "monza", "name": "Monza", "place_name": "Monza", "cc": "it", "length": 5.793, "turns": 11,
                 "type": "RACE", "direction": "CLOCKWISE"}]
    c = circuit_cards(circuits, races, results)[0]
    assert (c["races"], c["first"], c["last"], c["pole_win"]) == (2, 2020, 2021, 50.0)
    assert c["winners"] == [["a", 2]] and c["teams"] == [["ferrari", 1], ["mclaren", 1]]


def test_engine_drivers_title_goes_to_the_champions_most_used_engine():
    results = [res(1, 1983, "piquet", 1, team="brabham", engine="bmw"),
               res(2, 1983, "piquet", 2, team="brabham", engine="bmw"),
               res(3, 1983, "piquet", 3, team="brabham", engine="ford", pole=True)]
    entries = [{"year": 1983, "constructor_id": "brabham", "engine_manufacturer_id": "bmw"},
               {"year": 1983, "constructor_id": "brabham", "engine_manufacturer_id": "ford"}]
    engines = [{"id": "bmw", "name": "BMW", "cc": "de"}, {"id": "ford", "name": "Ford", "cc": "us"}]
    index, pages = engine_payloads(engines, entries, results, [], {1983: "piquet"})
    bmw = next(e for e in index if e["id"] == "bmw")
    assert (bmw["wins"], bmw["d_titles"], bmw["c_titles"], bmw["teams"]) == (1, 1, 0, 1)
    assert pages["ford"]["years"] == [{"year": 1983, "teams": ["brabham"], "wins": 0, "poles": 1, "c_title": None,
                                       "d_title": None}]

def format_answer(intent, data):
    if not data:
        return "No information found in the graph."

    # 1️⃣ Apps connected to Primary DB
    if intent == "apps_connected_to_primary_db":
        apps = [row["app"] for row in data]
        return f"Apps connected to Primary DB: {', '.join(apps)}"

    # 2️⃣ Replication info
    if intent == "replication_info":
        src = data[0]["source"]
        replica = data[0]["replica"]
        return f"Data is replicated from {src} to {replica}."

    # 3️⃣ Traffic routing to app
    if intent == "traffic_to_app":
        web = data[0]["web"]
        app = data[0]["app"]
        return f"Traffic reaches {app} through {web}."

    # Fallback
    return "Here is the information from the graph: " + str(data)

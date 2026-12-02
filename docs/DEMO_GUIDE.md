# Hackathon demonstration

1. Build the frontend and start `backend/run_local.py --demo --port 8081`. Open [SafeStride’s local demo](http://127.0.0.1:8081/routes). The local demo has its own SQLite database and session cookie.
2. The starting trip is Juniper Library → Cedar Metro. **Along this route** shows five illustrative streetlight pins, a simulated 15-minute pedestrian count, and fictional incidents. The map and sample indicators work without external network access.
3. Select the shortest route and open the street lighting factor. Identify mapped lit, mapped unlit and unknown route lengths. Contrast those labels with evidence confidence and data coverage.
4. Enable **Night Safety Mode** and move the safety versus speed slider to its safety-prioritised end. Show the changed weights and the night overlay. Open **Compare routes** and review common evidence and extra walking time.
5. Save a route, open **Saved Routes** and select **Reanalyse route**. Try **Share route** to see the one-time snapshot and authorised system share action.
6. Open **Report a Spot**, choose a synthetic-demo point or type `12.97730, 77.59180`, choose a category, and submit. Show the pending, unverified state.
7. Open **Emergency Assistance** and point out the India 112 link and explicit snapshot controls. Avoid initiating an actual emergency call during the demo.
8. Show the mobile layout and review the disclaimer. Review the separate live-data prerequisites in the README if credentials and connectivity are available.


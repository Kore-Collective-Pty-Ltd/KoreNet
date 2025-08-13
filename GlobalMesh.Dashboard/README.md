Global Mesh Dashboard

Overview
- Mock dashboard to visualize the Global Infinity Mesh topology, hub, partners, Vale bridge, regions, nodes, and pairings.
- Data source: public/data/global_mesh.example.json (copied from docs folder).

Setup
- Requires Node.js 18+.
- Install dependencies:
  npm install

Run
- Development server:
  npm run dev
- Build:
  npm run build
- Preview production build:
  npm run preview

Data
- The dashboard loads mock data from /public/data/global_mesh.example.json.
- Update docs/global_mesh.example.json and copy it into public/data to reflect changes.

Notes
- This is a scaffold for visualization only and does not perform live transfers.

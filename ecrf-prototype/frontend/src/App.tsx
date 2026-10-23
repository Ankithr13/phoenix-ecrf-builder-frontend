import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import Protocols from "./pages/Protocols";

export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Protocols />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Layout>
  );
}

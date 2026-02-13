"use client";

import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

export default function Home() {
  const router = useRouter();
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
    const token = localStorage.getItem("token");
    if (token) {
      router.push("/dashboard");
    }
  }, [router]);

  if (!mounted) return null;

  return (
    <div className="min-h-screen flex flex-col items-center justify-center bg-black text-white p-4">
      <div className="max-w-xl text-center space-y-8">
        <h1 className="text-5xl font-bold tracking-tighter bg-gradient-to-r from-indigo-400 to-purple-500 bg-clip-text text-transparent">
          Agent System
        </h1>
        <p className="text-zinc-400 text-lg">
          Plataforma de gestión de agentes inteligentes para restaurantes.
          Administra reservas, conversaciones y configuraciones en un solo lugar.
        </p>
        
        <div className="flex justify-center gap-4">
          <Link 
            href="/login"
            className="group flex items-center gap-2 bg-indigo-600 hover:bg-indigo-700 text-white px-6 py-3 rounded-full font-medium transition-all"
          >
            Iniciar Sesión
            <ArrowRight className="h-4 w-4 group-hover:translate-x-1 transition-transform" />
          </Link>
        </div>
      </div>
      
      <div className="absolute bottom-8 text-zinc-600 text-sm">
        &copy; 2024 Agent System Inc.
      </div>
    </div>
  );
}

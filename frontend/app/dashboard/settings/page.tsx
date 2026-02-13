"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import api from "@/lib/api";
import { useState } from "react";
import { Save, RefreshCw } from "lucide-react";

export default function SettingsPage() {
  const queryClient = useQueryClient();
  const { data: agents, isLoading } = useQuery({
    queryKey: ["agent-configs"],
    queryFn: async () => {
      const res = await api.get("/config/agents");
      // If no agents found yet, return empty list or mock default
      return res.data; 
    }
  });

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold text-white mb-6">Ajustes de Agentes</h2>
      
      {isLoading && <div className="text-zinc-500">Cargando configuración...</div>}

      <div className="grid gap-6">
        {agents?.map((agent: any) => (
            <AgentConfigEditor key={agent.id} agent={agent} />
        ))}

        {!isLoading && (!agents || agents.length === 0) && (
            <div className="text-zinc-500">
                No hay agentes configurados para editar.
                Se crearán automáticamente cuando se ejecute el backend.
            </div>
        )}
      </div>
    </div>
  );
}

function AgentConfigEditor({ agent }: { agent: any }) {
    const [prompt, setPrompt] = useState(agent.system_prompt);
    const [temperature, setTemperature] = useState(agent.temperature);
    const [loading, setLoading] = useState(false);

    const updateMutation = useMutation({
        mutationFn: async () => {
            await api.patch(`/config/agents/${agent.name}`, {
                system_prompt: prompt,
                temperature: Number(temperature)
            });
        },
        onSuccess: () => {
             alert("Configuración actualizada correctamente");
        }
    });

    return (
        <div className="bg-zinc-900 border border-zinc-800 rounded-lg p-6">
            <div className="flex justify-between items-start mb-6">
                <div>
                    <h3 className="text-lg font-bold text-white capitalize">{agent.name.replace('_', ' ')}</h3>
                    <p className="text-sm text-zinc-500">{agent.description || "Sin descripción"}</p>
                </div>
                <div className="bg-zinc-950 px-3 py-1 rounded text-xs font-mono text-zinc-400">
                    {agent.model}
                </div>
            </div>

            <div className="space-y-4">
                <div>
                    <label className="block text-sm font-medium text-zinc-300 mb-2">System Prompt</label>
                    <textarea 
                        value={prompt}
                        onChange={(e) => setPrompt(e.target.value)}
                        className="w-full h-40 bg-zinc-950 border border-zinc-800 text-zinc-200 rounded p-3 font-mono text-sm focus:ring-1 focus:ring-indigo-500 focus:border-indigo-500 outline-none"
                    />
                </div>

                <div className="w-full max-w-xs">
                     <label className="block text-sm font-medium text-zinc-300 mb-2">Temperatura ({temperature})</label>
                     <input 
                        type="range" 
                        min="0" 
                        max="2" 
                        step="0.1" 
                        value={temperature}
                        onChange={(e) => setTemperature(e.target.value)}
                        className="w-full accent-indigo-500"
                     />
                </div>

                <div className="flex justify-end pt-4">
                    <button 
                        onClick={() => updateMutation.mutate()}
                        disabled={updateMutation.isPending}
                        className="bg-indigo-600 hover:bg-indigo-700 text-white px-4 py-2 rounded flex items-center gap-2 transition-colors disabled:opacity-50"
                    >
                        <Save className="h-4 w-4" />
                        {updateMutation.isPending ? "Guardando..." : "Guardar Cambios"}
                    </button>
                </div>
            </div>
        </div>
    )
}

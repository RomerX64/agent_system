"use client";

import { useQuery } from "@tanstack/react-query";
import api from "@/lib/api";
import { Terminal } from "lucide-react";

export default function LogsPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["system-logs"],
    queryFn: async () => {
      const res = await api.get("/system/logs");
      return res.data;
    }
  });

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold text-white mb-6">Logs del Sistema</h2>
      <div className="bg-zinc-950 rounded-lg border border-zinc-900 p-4 font-mono text-sm h-[600px] overflow-y-auto">
        {isLoading && <div className="text-zinc-500">Cargando logs...</div>}
        
        {data?.items?.map((log: any) => (
          <div key={log.id} className="mb-2 border-b border-zinc-900/50 pb-2 last:border-0">
             <div className="flex items-center gap-3 text-xs text-zinc-500 mb-1">
                <span className="text-blue-400">[{new Date(log.created_at).toISOString()}]</span>
                <span className="text-yellow-500 font-bold">{log.event_type}</span>
                {log.conversation_id && <span>Conversation: {log.conversation_id}</span>}
             </div>
             <pre className="text-zinc-300 whitespace-pre-wrap pl-4 border-l-2 border-zinc-800">
                {JSON.stringify(log.data, null, 2)}
             </pre>
          </div>
        ))}

        {!isLoading && (!data?.items || data.items.length === 0) && (
            <div className="text-zinc-600 italic">No hay logs recientes.</div>
        )}
      </div>
    </div>
  );
}

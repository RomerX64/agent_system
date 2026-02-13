"use client";

import { useQuery } from "@tanstack/react-query";
import api from "@/lib/api";
import Link from "next/link";
import { MessageSquare, Clock, ArrowRight } from "lucide-react";
import { cn } from "@/lib/utils";

export default function ConversationsPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["conversations"],
    queryFn: async () => {
      const res = await api.get("/conversations");
      return res.data;
    }
  });

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold text-white mb-6">Conversaciones Recientes</h2>

      {isLoading && <div className="text-zinc-500">Cargando...</div>}

      <div className="grid gap-4">
        {data?.items?.map((conversation: any) => (
          <Link 
            key={conversation.id} 
            href={`/dashboard/conversations/${conversation.id}`}
            className="block bg-zinc-900 border border-zinc-800 rounded-lg p-4 hover:border-primary/50 transition-colors group"
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-4">
                <div className={cn(
                  "p-3 rounded-full bg-zinc-950",
                  conversation.status === 'active' ? "text-green-500" : "text-zinc-500"
                )}>
                  <MessageSquare className="h-6 w-6" />
                </div>
                <div>
                  <h3 className="font-semibold text-white">
                    {conversation.user_id || "Usuario Desconocido"}
                  </h3>
                  <div className="flex items-center gap-2 text-sm text-zinc-400 mt-1">
                    <span className="bg-zinc-800 px-2 py-0.5 rounded text-xs uppercase text-zinc-500 font-bold">
                        {conversation.channel}
                    </span>
                    <span className="flex items-center gap-1">
                        <Clock className="h-3 w-3" />
                        {new Date(conversation.started_at).toLocaleString()}
                    </span>
                  </div>
                </div>
              </div>
              <ArrowRight className="h-5 w-5 text-zinc-600 group-hover:text-primary transition-colors" />
            </div>
          </Link>
        ))}

        {!isLoading && (!data?.items || data.items.length === 0) && (
            <div className="text-center py-12 text-zinc-500">No hay conversaciones registradas</div>
        )}
      </div>
    </div>
  );
}

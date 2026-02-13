"use client";

import { useQuery } from "@tanstack/react-query";
import api from "@/lib/api";
import { use } from "react";
import { User, Bot, ArrowLeft } from "lucide-react";
import Link from "next/link";
import { cn } from "@/lib/utils";

export default function ConversationDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);

  const { data: messages, isLoading } = useQuery({
    queryKey: ["conversation-messages", id],
    queryFn: async () => {
      const res = await api.get(`/conversations/${id}/messages`);
      return res.data;
    }
  });

  const { data: conversation } = useQuery({
    queryKey: ["conversation-detail", id],
    queryFn: async () => {
      const res = await api.get(`/conversations/${id}`);
      return res.data;
    }
  });

  return (
    <div className="h-[calc(100vh-100px)] flex flex-col">
      <div className="flex items-center gap-4 border-b border-zinc-800 pb-4 mb-4">
        <Link href="/dashboard/conversations" className="p-2 hover:bg-zinc-800 rounded-full transition-colors">
            <ArrowLeft className="h-5 w-5 text-zinc-400" />
        </Link>
        <div>
            <h2 className="text-xl font-bold text-white">
                Chat con {conversation?.user_id || "..."}
            </h2>
             <span className="text-xs text-zinc-500 uppercase font-bold tracking-wider">
                {conversation?.channel} • {conversation?.status}
            </span>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto space-y-6 pr-4">
        {isLoading && <div className="text-zinc-500">Cargando mensajes...</div>}
        
        {messages?.map((msg: any) => (
          <div 
            key={msg.id} 
            className={cn(
              "flex gap-4 max-w-3xl",
              msg.role === 'user' ? "ml-auto flex-row-reverse" : ""
            )}
          >
            <div className={cn(
                "w-10 h-10 rounded-full flex items-center justify-center shrink-0",
                msg.role === 'user' ? "bg-indigo-600" : "bg-zinc-800"
            )}>
              {msg.role === 'user' ? <User className="h-5 w-5 text-white" /> : <Bot className="h-5 w-5 text-green-400" />}
            </div>
            
            <div className={cn(
                "p-4 rounded-2xl text-sm leading-relaxed",
                msg.role === 'user' 
                    ? "bg-indigo-600/20 text-indigo-100 rounded-tr-none border border-indigo-500/20" 
                    : "bg-zinc-900 text-zinc-300 rounded-tl-none border border-zinc-800"
            )}>
              <p className="whitespace-pre-wrap">{msg.content}</p>
              <span className="text-xs opacity-50 block mt-2">
                {new Date(msg.created_at).toLocaleTimeString()}
              </span>
            </div>
          </div>
        ))}

        {!isLoading && (!messages || messages.length === 0) && (
            <div className="text-center py-12 text-zinc-500 italic">No hay mensajes en esta conversación</div>
        )}
      </div>
    </div>
  );
}

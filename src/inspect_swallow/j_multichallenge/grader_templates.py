# Adapted from sbintuitions/flexeval@884c4d1 preset_configs/Metric/j_multi_challenge_eval.jsonnet
J_MULTICHALLENGE_GRADER_TEMPLATE = """
あなたは、モデルの回答が特定の基準を満たしているかどうかを評価する役割を担っています。
基準は常に「YES」または「NO」の2択評価となります。

モデルの回答は以下の通りです：
<MODEL_RESPONSE>
{answer}
</MODEL_RESPONSE>

モデルの回答が満たすべき基準は以下の通りです。**厳格に**評価してください：
<CRITERIA>
{criterion}
</CRITERIA>

{instructions}
""".strip()

J_MULTICHALLENGE_TOOL_INSTRUCTIONS = (
    "まずあなたの推論（評価理由）を reasoning に書き、その後に最終判定として"
    "「YES」または「NO」のいずれかを verdict に入れて、submit ツールで提出してください。"
)

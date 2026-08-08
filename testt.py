import sys
sys.path.append("src")

from agent.cities import get_expansion_candidate

result = get_expansion_candidate(["honolulu"])
print("Expansion candidate for Honolulu:", result)
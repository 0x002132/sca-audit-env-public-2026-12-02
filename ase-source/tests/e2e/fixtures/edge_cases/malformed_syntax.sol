// Intentionally corrupted syntax fixture to verify indexer resilience
contract BrokenSyntaxContract {
    uint256 public intactField;
    function brokenHeader(( uint256 a === ;;;
        unclosedBrace {
            if (true {
                return @@@ ???
    function validNeighborAfterNoise() external view returns (uint256) {
        return intactField;
    }

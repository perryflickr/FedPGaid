"""
智能合约管理器
处理与区块链智能合约的交互
"""

import asyncio
import json
import logging
import os
from typing import Dict, Any, List, Optional
from datetime import datetime
from hexbytes import HexBytes

try:
    from web3 import Web3
    from web3.middleware import geth_poa_middleware
except Exception:  # 允许在无web3环境下导入本模块（例如未安装或前端构建）
    Web3 = None
    def geth_poa_middleware(x):
        return x

logger = logging.getLogger(__name__)


class SmartContractManager:
    """智能合约管理器"""
    
    def __init__(self, config: Dict[str, Any]):
        """
        初始化智能合约管理器
        
        Args:
            config: 区块链配置
        """
        self.config = config
        self.contract_address = config.get("contract_address")
        self.network = config.get("network", "development")
        self.is_mock = self.network == "development"
        self.rpc_url = config.get("rpc_url") or os.getenv("ETH_RPC_URL")
        self.chain_id = config.get("chain_id") or int(os.getenv("ETH_CHAIN_ID", "0") or 0)
        self.owner_address = config.get("owner_address") or os.getenv("ETH_OWNER_ADDRESS")
        self.owner_private_key = config.get("owner_private_key") or os.getenv("ETH_OWNER_PRIVATE_KEY")
        self.contract_abi = config.get("contract_abi") or CONFIG_CONTRACT_ABI
        self.contract = None
        
        # 模拟合约存储
        self.mock_storage = {
            "tasks": {},
            "parameters": {},
            "verifications": {},
            "transactions": []
        }
        
        # Web3 初始化（非开发网络才初始化）
        if not self.is_mock and Web3 is not None and self.rpc_url:
            self.w3 = Web3(Web3.HTTPProvider(self.rpc_url, request_kwargs={"timeout": config.get("timeout", 30)}))
            # 处理POA链（如Goerli、Polygon等）
            try:
                self.w3.middleware_onion.inject(geth_poa_middleware, layer=0)
            except Exception:
                pass
            if self.contract_address and self.contract_abi:
                self.contract = self.w3.eth.contract(address=Web3.to_checksum_address(self.contract_address), abi=self.contract_abi)
        else:
            self.w3 = None

        logger.info(f"智能合约管理器初始化，模式: {'模拟' if self.is_mock else '真实'}, 网络: {self.network}")
    
    async def register_task(
        self, 
        task_id: str, 
        owner_address: str, 
        participants: List[str], 
        data_hash: str
    ) -> str:
        """
        在智能合约中注册训练任务
        
        Args:
            task_id: 任务ID
            owner_address: 任务所有者地址
            participants: 参与者列表
            data_hash: 数据哈希
            
        Returns:
            交易哈希
        """
        logger.info(f"注册任务到智能合约: {task_id}")
        
        if self.is_mock or not self.w3 or not self.contract or not self.owner_private_key:
            return await self._mock_register_task(task_id, owner_address, participants, data_hash)
        
        try:
            # 真实链上交易
            nonce = self.w3.eth.get_transaction_count(Web3.to_checksum_address(self.owner_address))
            tx = self.contract.functions.registerTask(
                task_id,
                Web3.to_checksum_address(self.owner_address),
                [Web3.to_checksum_address(p) if Web3.is_address(p) else Web3.to_checksum_address(self.owner_address) for p in participants],
                Web3.to_bytes(hexstr=data_hash)
            ).build_transaction({
                'from': Web3.to_checksum_address(self.owner_address),
                'nonce': nonce,
                'chainId': self.chain_id or self.w3.eth.chain_id,
                'gas': self.config.get('gas_limit', 3_000_000),
                'gasPrice': self.w3.to_wei(self.config.get('gas_price_gwei', 20), 'gwei') if isinstance(self.config.get('gas_price_gwei'), (int, float)) else self.config.get('gas_price', self.w3.eth.gas_price)
            })
            signed = self.w3.eth.account.sign_transaction(tx, private_key=self.owner_private_key)
            tx_hash = self.w3.eth.send_raw_transaction(signed.rawTransaction)
            return tx_hash.hex()
        except Exception as e:
            logger.error(f"智能合约任务注册失败: {str(e)}")
            raise
    
    async def record_parameter_transfer(
        self,
        task_id: str,
        round_number: int,
        participant_address: str,
        parameter_hash: str,
        data_hash: str
    ) -> str:
        """
        记录参数传输到智能合约
        
        Args:
            task_id: 任务ID
            round_number: 轮次号
            participant_address: 参与者地址
            parameter_hash: 参数哈希
            data_hash: 数据哈希
            
        Returns:
            交易哈希
        """
        logger.info(f"记录参数传输: {task_id} 轮次 {round_number}")
        
        if self.is_mock or not self.w3 or not self.contract or not self.owner_private_key:
            return await self._mock_record_parameter(
                task_id, round_number, participant_address, parameter_hash, data_hash
            )
        
        try:
            nonce = self.w3.eth.get_transaction_count(Web3.to_checksum_address(self.owner_address))
            tx = self.contract.functions.recordParameterTransfer(
                task_id,
                round_number,
                Web3.to_checksum_address(self.owner_address if not Web3.is_address(participant_address) else participant_address),
                Web3.to_bytes(hexstr=parameter_hash),
                Web3.to_bytes(hexstr=data_hash)
            ).build_transaction({
                'from': Web3.to_checksum_address(self.owner_address),
                'nonce': nonce,
                'chainId': self.chain_id or self.w3.eth.chain_id,
                'gas': self.config.get('gas_limit', 3_000_000),
                'gasPrice': self.w3.to_wei(self.config.get('gas_price_gwei', 20), 'gwei') if isinstance(self.config.get('gas_price_gwei'), (int, float)) else self.config.get('gas_price', self.w3.eth.gas_price)
            })
            signed = self.w3.eth.account.sign_transaction(tx, private_key=self.owner_private_key)
            tx_hash = self.w3.eth.send_raw_transaction(signed.rawTransaction)
            return tx_hash.hex()
            
        except Exception as e:
            logger.error(f"智能合约参数记录失败: {str(e)}")
            raise
    
    async def record_verification_proof(
        self,
        task_id: str,
        watermark_id: str,
        verification_result: bool,
        confidence_score: int,
        data_hash: str
    ) -> str:
        """
        记录验证证明到智能合约
        
        Args:
            task_id: 任务ID
            watermark_id: 水印ID
            verification_result: 验证结果
            confidence_score: 置信度分数（整数，0-100）
            data_hash: 数据哈希
            
        Returns:
            交易哈希
        """
        logger.info(f"记录验证证明: {task_id} 水印 {watermark_id}")
        
        if self.is_mock or not self.w3 or not self.contract or not self.owner_private_key:
            return await self._mock_record_verification(
                task_id, watermark_id, verification_result, confidence_score, data_hash
            )
        
        try:
            nonce = self.w3.eth.get_transaction_count(Web3.to_checksum_address(self.owner_address))
            tx = self.contract.functions.recordVerificationProof(
                task_id,
                watermark_id,
                bool(verification_result),
                int(confidence_score),
                Web3.to_bytes(hexstr=data_hash)
            ).build_transaction({
                'from': Web3.to_checksum_address(self.owner_address),
                'nonce': nonce,
                'chainId': self.chain_id or self.w3.eth.chain_id,
                'gas': self.config.get('gas_limit', 3_000_000),
                'gasPrice': self.w3.to_wei(self.config.get('gas_price_gwei', 20), 'gwei') if isinstance(self.config.get('gas_price_gwei'), (int, float)) else self.config.get('gas_price', self.w3.eth.gas_price)
            })
            signed = self.w3.eth.account.sign_transaction(tx, private_key=self.owner_private_key)
            tx_hash = self.w3.eth.send_raw_transaction(signed.rawTransaction)
            return tx_hash.hex()
            
        except Exception as e:
            logger.error(f"智能合约验证记录失败: {str(e)}")
            raise
    
    async def get_task_records(self, task_id: str) -> List[Dict[str, Any]]:
        """
        获取任务相关的所有区块链记录
        
        Args:
            task_id: 任务ID
            
        Returns:
            记录列表
        """
        logger.info(f"查询任务记录: {task_id}")
        
        if self.is_mock:
            return await self._mock_get_task_records(task_id)
        
        try:
            # 真实区块链查询
            # events = contract.events.TaskEvent.getLogs(
            #     fromBlock=0,
            #     argument_filters={'taskId': task_id}
            # )
            
            # 临时返回模拟结果
            return await self._mock_get_task_records(task_id)
            
        except Exception as e:
            logger.error(f"查询任务记录失败: {str(e)}")
            return []
    
    async def get_transaction_status(self, tx_hash: str) -> str:
        """
        获取交易状态
        
        Args:
            tx_hash: 交易哈希
            
        Returns:
            交易状态（pending/confirmed/failed）
        """
        if self.is_mock or not self.w3:
            return "confirmed"  # 模拟模式下总是确认
        
        try:
            receipt = self.w3.eth.get_transaction_receipt(HexBytes(tx_hash))
            if receipt is None:
                return "pending"
            return "confirmed" if int(receipt.status) == 1 else "failed"
            
        except Exception as e:
            logger.error(f"查询交易状态失败: {str(e)}")
            return "failed"
    
    async def get_contract_stats(self) -> Dict[str, Any]:
        """
        获取合约统计信息
        
        Returns:
            统计信息
        """
        if self.is_mock:
            return {
                "total_tasks": len(self.mock_storage["tasks"]),
                "total_parameters": len(self.mock_storage["parameters"]),
                "total_verifications": len(self.mock_storage["verifications"]),
                "total_transactions": len(self.mock_storage["transactions"])
            }
        
        try:
            # 真实合约查询
            # stats = contract.functions.getContractStats().call()
            
            # 临时返回模拟统计
            return {
                "total_tasks": len(self.mock_storage["tasks"]),
                "total_parameters": len(self.mock_storage["parameters"]),
                "total_verifications": len(self.mock_storage["verifications"]),
                "total_transactions": len(self.mock_storage["transactions"])
            }
            
        except Exception as e:
            logger.error(f"获取合约统计失败: {str(e)}")
            return {}
    
    # 模拟方法（开发环境）
    
    async def _mock_register_task(
        self, 
        task_id: str, 
        owner_address: str, 
        participants: List[str], 
        data_hash: str
    ) -> str:
        """模拟任务注册"""
        import uuid
        
        tx_hash = f"0x{uuid.uuid4().hex}"
        
        # 存储到模拟存储
        self.mock_storage["tasks"][task_id] = {
            "owner_address": owner_address,
            "participants": participants,
            "data_hash": data_hash,
            "timestamp": datetime.utcnow().isoformat(),
            "tx_hash": tx_hash
        }
        
        self.mock_storage["transactions"].append({
            "tx_hash": tx_hash,
            "event_type": "task_registration",
            "task_id": task_id,
            "block_number": len(self.mock_storage["transactions"]) + 1,
            "timestamp": datetime.utcnow().isoformat(),
            "data_hash": data_hash
        })
        
        # 模拟网络延迟
        await asyncio.sleep(0.1)
        
        logger.info(f"模拟任务注册完成: {tx_hash}")
        return tx_hash
    
    async def _mock_record_parameter(
        self,
        task_id: str,
        round_number: int,
        participant_address: str,
        parameter_hash: str,
        data_hash: str
    ) -> str:
        """模拟参数记录"""
        import uuid
        
        tx_hash = f"0x{uuid.uuid4().hex}"
        
        # 存储到模拟存储
        param_key = f"{task_id}_{round_number}_{participant_address}"
        self.mock_storage["parameters"][param_key] = {
            "task_id": task_id,
            "round_number": round_number,
            "participant_address": participant_address,
            "parameter_hash": parameter_hash,
            "data_hash": data_hash,
            "timestamp": datetime.utcnow().isoformat(),
            "tx_hash": tx_hash
        }
        
        self.mock_storage["transactions"].append({
            "tx_hash": tx_hash,
            "event_type": "parameter_transfer",
            "task_id": task_id,
            "block_number": len(self.mock_storage["transactions"]) + 1,
            "timestamp": datetime.utcnow().isoformat(),
            "data_hash": data_hash
        })
        
        await asyncio.sleep(0.1)
        
        logger.info(f"模拟参数记录完成: {tx_hash}")
        return tx_hash
    
    async def _mock_record_verification(
        self,
        task_id: str,
        watermark_id: str,
        verification_result: bool,
        confidence_score: int,
        data_hash: str
    ) -> str:
        """模拟验证记录"""
        import uuid
        
        tx_hash = f"0x{uuid.uuid4().hex}"
        
        # 存储到模拟存储
        verify_key = f"{task_id}_{watermark_id}"
        self.mock_storage["verifications"][verify_key] = {
            "task_id": task_id,
            "watermark_id": watermark_id,
            "verification_result": verification_result,
            "confidence_score": confidence_score,
            "data_hash": data_hash,
            "timestamp": datetime.utcnow().isoformat(),
            "tx_hash": tx_hash
        }
        
        self.mock_storage["transactions"].append({
            "tx_hash": tx_hash,
            "event_type": "verification_proof",
            "task_id": task_id,
            "block_number": len(self.mock_storage["transactions"]) + 1,
            "timestamp": datetime.utcnow().isoformat(),
            "data_hash": data_hash
        })
        
        await asyncio.sleep(0.1)
        
        logger.info(f"模拟验证记录完成: {tx_hash}")
        return tx_hash
    
    async def _mock_get_task_records(self, task_id: str) -> List[Dict[str, Any]]:
        """模拟获取任务记录"""
        records = []
        
        # 查找所有相关交易
        for tx in self.mock_storage["transactions"]:
            if tx.get("task_id") == task_id:
                records.append(tx)
        
        # 按时间排序
        records.sort(key=lambda x: x["timestamp"])
        
        logger.info(f"模拟查询到 {len(records)} 条记录")
        return records


# 智能合约ABI定义（示例）
CONFIG_CONTRACT_ABI = [
    {
        "inputs": [
            {"name": "taskId", "type": "string"},
            {"name": "owner", "type": "address"},
            {"name": "participants", "type": "address[]"},
            {"name": "dataHash", "type": "bytes32"}
        ],
        "name": "registerTask",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function"
    },
    {
        "inputs": [
            {"name": "taskId", "type": "string"},
            {"name": "roundNumber", "type": "uint256"},
            {"name": "participant", "type": "address"},
            {"name": "parameterHash", "type": "bytes32"},
            {"name": "dataHash", "type": "bytes32"}
        ],
        "name": "recordParameterTransfer",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function"
    },
    {
        "inputs": [
            {"name": "taskId", "type": "string"},
            {"name": "watermarkId", "type": "string"},
            {"name": "result", "type": "bool"},
            {"name": "confidence", "type": "uint8"},
            {"name": "dataHash", "type": "bytes32"}
        ],
        "name": "recordVerificationProof",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function"
    }
]